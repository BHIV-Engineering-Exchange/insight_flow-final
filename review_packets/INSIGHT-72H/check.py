import os, sys, time, tempfile, shutil, subprocess, secrets, json, socket
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright

packet = Path(__file__).resolve().parent
flow = packet.parents[1]
core = flow.parent / "InsightCore"
services = {}
results = {}
def url(name):
    return "http://127.0.0.1:" + str(ports[name])

def start(name):
    target = "bucket.main:app" if name == "bucket" else "main:app"
    services[name] = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", target,
        "--host", "127.0.0.1", "--port", str(ports[name]), "--no-access-log"],
        cwd=root/name, env={**os.environ, **config[name]}, stdout=subprocess.DEVNULL)
    for _ in range(100):
        if services[name].poll() is not None:
            raise RuntimeError(name)
        try:
            if requests.get(url(name)+"/openapi.json",timeout=1).ok:
                return
        except requests.ConnectionError:
            time.sleep(.1)
    raise TimeoutError(name)

def stop(name):
    proc=services.pop(name)
    proc.terminate()
    proc.wait(timeout=10)

def check(label, response, code):
    results[label]=response.status_code
    assert response.status_code==code,(label,response.status_code)
    return response.json()

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    ports={}
    for name in ("core","bridge","bucket","flow"):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            ports[name]=sock.getsockname()[1]
        (root/name).mkdir()
    for name,source in (("core",core),("bridge",core/"insight-bridge"),("flow",flow)):
        shutil.copy(source/"main.py",root/name)
    shutil.copy(flow/"suite.html",root/"flow")
    for name,package in (("bucket","bucket"),("flow","app")):
        shutil.copytree(flow/package,root/name/package,ignore=shutil.ignore_patterns("*.db","*.env","__pycache__"))
    token=secrets.token_hex(32)
    secret=secrets.token_hex(32)
    signing_key=secrets.token_hex(32)
    config={
        "core":dict(JWT_SECRET=signing_key,CORE_CLIENT_SECRET=secret),
        "bridge":dict(INSIGHT_SANDBOX="1",JWT_SECRET=signing_key,
                      FLOW_URL=url("flow")+"/telemetry/ingest",INGESTION_TOKEN=token),
        "bucket":dict(BUCKET_DB_PATH=str(root/"audit.db")),
        "flow":dict(SUITE_CORE_SECRET=secret,SUITE_CORE_URL=url("core"),
                    SUITE_BRIDGE_URL=url("bridge"),INSIGHT_CLIENT_ID="suite-sandbox",
                    TELEMETRY_BUCKET_ENDPOINT=url("bucket")+"/audit",INSIGHTFLOW_TOKEN=token),
    }
    headers={"X-Insight-Token":token}
    try:
        for name in ports:
            start(name)
        route=url("bridge")+"/enforce"
        body={"resource":"synthetic","action":"preview"}
        check("missing grant",requests.post(route,json=body),401)
        check("schema",requests.post(route,json={}),422)
        def issue():
            grant=requests.post(url("core")+"/auth/issue",json={"client_id":"suite-sandbox","client_secret":secret}).json()
            return {"Authorization":"Bearer "+grant["access_token"]}
        grant=issue()
        def review():
            return requests.post(route,json=body,headers=grant,timeout=10)
        receipt=check("preview",review(),200)
        results["receipt"]=receipt
        check("replay",review(),409)
        stop("bridge")
        check("bridge outage",requests.post(url("flow")+"/suite/sandbox?action=preview",headers=headers),503)
        start("bridge")
        check("restart replay",review(),409)
        stop("bucket")
        grant=issue()
        check("store outage",review(),503)
        start("bucket")
        check("recovery",review(),200)
        record=check("readback",requests.get(url("flow")+"/telemetry",params={"trace_id":receipt["trace_id"]},headers=headers),200)
        assert len(record["events"])==1 and record["events"][0]["audit_id"]==receipt["audit_id"]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="chrome",headless=True)
            page=browser.new_page()
            page.set_default_timeout(7000)
            page.goto(url("flow")+"/suite")
            page.fill("input[type=password]",token)
            page.click("button.primary")
            page.wait_for_selector("#list button")
            page.click("#write")
            page.wait_for_selector("#list span.bad")
            page.click("#preview")
            page.get_by_text("Preview recorded.").wait_for()
            for view in ["Flow","Core","Bridge","Evidence"]:
                page.get_by_role("button",name=view,exact=True).click()
                page.locator("#list button").first.click()
                page.screenshot(path=packet/(view+".png"),full_page=True)
            page.set_viewport_size({"width":390,"height":844})
            page.fill("#search input",receipt["trace_id"])
            page.click("#search button")
            page.wait_for_function("document.querySelectorAll('#list button').length === 1")
            page.click("#list button")
            assert receipt["audit_id"] in page.inner_text("#detail")
            page.screenshot(path=packet/"mobile.png",full_page=True)
            browser.close()
        results["browser"]="4 views, denial, preview and mobile trace lookup passed"
        (packet/"acceptance.json").write_text(json.dumps(results,indent=2))
        print(results)
    finally:
        for name in list(services):
            stop(name)
