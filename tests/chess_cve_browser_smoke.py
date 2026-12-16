"""Viewport/touch regression of the native bundle, with a test host (not ChatGPT)."""
import json
from pathlib import Path
import sys
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from playwright.sync_api import sync_playwright, expect
from starlette.testclient import TestClient

from cee.chess_mcp_oauth import SCOPE, app_for
from cee.cve_mcp import RESOURCE
from chess_mcp_oauth_smoke import CONF, PGN

HOST = """<!doctype html><meta name=viewport content="width=device-width, initial-scale=1">
<style>body,iframe{margin:0;padding:0;border:0}iframe{width:100%;height:1350px}</style>
<script>
window.addEventListener('message', async ({source,data:m})=>{
  const fr=document.querySelector('iframe');
  if(source!==fr?.contentWindow||m.jsonrpc!=='2.0')return;
  const send=x=>fr.contentWindow.postMessage({jsonrpc:'2.0',...x},'*');
  if(m.method==='ui/initialize'){
    send({id:m.id,result:{protocolVersion:m.params.protocolVersion,hostInfo:{name:'CVE laboratory',version:'1.0.0'},hostCapabilities:{serverTools:{}},hostContext:{}}});
  }else if(m.method==='ui/notifications/initialized'){
    send({method:'ui/notifications/tool-result',params:INITIAL});
  }else if(m.method==='tools/call'){
    const result=await fetch('/test-tool',{method:'POST',body:JSON.stringify(m.params)}).then(r=>r.json());
    setTimeout(()=>send({id:m.id,result}),450);
  }else if(m.id!==undefined)send({id:m.id,result:{}});
});
</script><iframe src="/widget" sandbox="allow-scripts"></iframe>"""


def run(binary, browser_path, evidence):
    signer = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    class Keys:
        async def get(self,kid):
            return signer.public_key() if kid == "cve-test" else None

    token = jwt.encode(dict(iss=CONF.issuer,aud=CONF.resource,sub=CONF.owner_subject,
                            client_id=CONF.client_id,iat=int(time.time())-1,
                            exp=int(time.time())+300,jti="test",scope=SCOPE),
                       signer,algorithm="RS256",headers={"typ":"at+jwt","kid":"cve-test"})
    with TestClient(app_for(Path(binary),CONF,Keys(),cve_enabled=True),
                    base_url="https://chess.example.test") as server:
        def mcp(method, params):
            r = server.post("/mcp",headers={"Accept":"application/json,text/event-stream","Authorization":"Bearer "+token,
                            "MCP-Protocol-Version":"2025-11-25"},
                            json={"jsonrpc":"2.0","id":1,"method":method,"params":params})
            assert r.status_code==200
            return r.json()["result"]

        first = mcp("tools/call",{"name":"cve_board","arguments":dict(format="pgn",position=PGN,depth=8,multipv=2,
            overlays=[dict(ply=0,source="mcep",origin="e2",target="e4",label="Abrir el centro"),
                      dict(ply=0,source="csr",target="d4",label="Comparar control central")])})
        widget = mcp("resources/read",{"uri":RESOURCE})["contents"][0]["text"]
        calls = []
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=browser_path,args=["--no-sandbox"])
            outcomes=[]
            for width,dpr,touch in [(320,2,True),(390,3,True),(1000,1,False)]:
                context=browser.new_context(viewport={"width":width,"height":900},device_scale_factor=dpr,
                                            has_touch=touch,is_mobile=touch)
                page=context.new_page()
                def dispatch(route):
                    path=route.request.url.split("app.test")[-1]
                    if path=="/":
                        route.fulfill(content_type="text/html",body=HOST.replace("INITIAL",json.dumps(first)))
                    elif path=="/widget":
                        route.fulfill(content_type="text/html",body=widget)
                    elif path=="/test-tool":
                        args=route.request.post_data_json
                        calls.append(args)
                        wire=mcp("tools/call",args)
                        # Test both protocol-valid layouts with real engine output.
                        if touch:
                            value=wire.get("structuredContent") or json.loads(wire["content"][0]["text"])
                            wire={"structuredContent":{},"content":[{"type":"text","text":"metadata"},
                                                                   {"type":"text","text":json.dumps(value)}]}
                        route.fulfill(json=wire)
                    else:
                        route.abort()
                page.route("**/*",dispatch)
                page.goto("http://app.test/")
                f=page.frame_locator("iframe")
                expect(f.locator("#widget")).to_be_visible()
                expect(f.locator("#release-id")).to_have_text("ESA v1.0.1-RC1")
                expect(f.locator("#board svg use")).to_have_count(32)
                expect(f.locator("#scale")).to_have_value("balanced")
                expect(f.locator("#palette")).to_have_value("lichess")
                expect(f.locator("#frame-style")).to_have_value("minimal")
                click=lambda el: el.tap() if touch else el.click()
                click(f.get_by_role("button",name="Inicio",exact=True))
                expect(f.locator("#board line[marker-end='url(#marks-mcep)']")).to_have_count(1)
                expect(f.locator("#board circle[stroke='#324da6']")).to_have_count(1)
                expect(f.locator("#bar")).to_be_visible()
                expect(f.locator("#pvs button")).to_have_count(2)
                click(f.locator("#pvs button").last)
                expect(f.locator("#frame")).to_contain_text("Variante")
                expect(f.locator("#bar")).to_be_hidden()
                click(f.locator("#refresh"))
                expect(f.locator("#status")).to_contain_text("respondió")
                expect(f.locator("#bar")).to_be_visible()
                assert calls[-1]["name"]=="cve_evaluate" and calls[-1]["arguments"]["fen"]!=first["structuredContent"]["engine_evidence"]["positions"][0]["fen"]
                value=f.locator("#bar").get_attribute("value")
                assert 0.0<=float(value)<=100.0
                click(f.locator("#unbranch"))
                expect(f.locator("#frame")).to_contain_text("0 / 10")
                # A verified callback returns while another position is on screen.
                click(f.locator("#pvs button").last)
                click(f.locator("#next"))
                click(f.locator("#refresh"))
                click(f.locator("#notation button").last)
                expect(f.locator("#frame")).to_contain_text("10 / 10")
                expect(f.locator("#status")).to_contain_text("posición cambió")
                expect(f.locator("#bar")).to_be_hidden()
                expect(f.locator("#evaluation")).to_contain_text("Sin evaluación")

                click(f.locator("#notation button").last)
                expect(f.locator("#frame")).to_contain_text("10 / 10")
                expect(f.locator("#board svg")).to_have_attribute("viewBox","0 0 488 488")
                expect(f.locator("#board svg use").first).to_have_attribute("width","53.2")
                f.locator("#scale").select_option("full")
                expect(f.locator("#board svg use").first).to_have_attribute("width","56")
                f.locator("#scale").select_option("balanced")
                f.locator("#palette").select_option("cve")
                expect(f.locator("#board [fill='#9c7759']").first).to_be_visible()
                f.locator("#palette").select_option("lichess")
                f.locator("#frame-style").select_option("classic")
                expect(f.locator("#board [fill='#292923']").first).to_be_visible()
                f.locator("#frame-style").select_option("minimal")
                coord=f.locator("#board .cve-coordinate").first
                font=coord.evaluate("e=>getComputedStyle(e).fontSize")
                assert font==("18px" if touch else "12px"),font
                box=f.locator("#board svg").bounding_box()
                assert abs(box["width"]-box["height"])<=1
                assert f.locator("body").evaluate("e=>e.scrollWidth<=innerWidth+1")
                click(f.get_by_role("button",name="Inicio",exact=True))
                f.locator("#board svg").screenshot(path=str(Path(evidence)/f"native-{width}-{dpr}x.png"))
                outcomes.append(dict(width=width,dpr=dpr,touch=touch,font_svg=font,
                                     font_css_px=round(float(font[:-2])*box["width"]/488,2),branch_call=True,stale_callback_rejected=True,bar_value=float(value)))
                context.close()
            browser.close()
        assert len(calls)==6
        print(json.dumps({"host":"local harness, not ChatGPT","browser":browser.version,"results":outcomes}))

if __name__=="__main__":
    run(*sys.argv[1:])
