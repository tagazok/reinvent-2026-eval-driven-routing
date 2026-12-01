const {JSDOM,VirtualConsole}=require("jsdom");
const BASE=process.argv[2];const hash=process.argv[3]||"";
const errs=[];const vc=new VirtualConsole();vc.on("jsdomError",e=>errs.push("jsdom:"+e.message));vc.on("error",e=>errs.push("console.error:"+String(e)));
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const ok=(c,m)=>{console.log((c?"PASS ":"FAIL ")+m); if(!c) process.exitCode=1;};
(async()=>{
 const d=await JSDOM.fromURL(BASE+hash,{runScripts:"dangerously",resources:"usable",pretendToBeVisual:true,beforeParse(w){w.fetch=(u,o)=>fetch(new URL(u,BASE),o)},virtualConsole:vc});
 const w=d.window,doc=w.document;w.addEventListener("unhandledrejection",e=>errs.push("rej:"+(e.reason&&e.reason.stack||e.reason)));
 for(let i=0;i<60;i++){await wait(250); if(doc.querySelector("#reqcard .small")&&/of \d+/.test(doc.querySelector("#reqcard .small").textContent))break;}
 // status panel for the selected version
 ok(/What is frozen/.test(doc.getElementById("verstatus").textContent)&&/Status/.test(doc.getElementById("verstatus").textContent),"status panel for v3 is rendered");
 // startup state from the hash
 ok(w.eval("S.mode")==="live"&&doc.querySelector("#modeseg [aria-pressed=true]").dataset.v==="live","startup hash opens in live mode");
 ok(w.eval("S.router")==="v3"&&w.eval("S.point")==="L80","startup hash selects v3 / L80");
 ok(w.eval("S.deciderPref")==="live","startup decider preference is live");
 const calls=[];
 const mk=(chosen,rec,live,agree)=>({router:w.eval("S.router"),point:w.eval("S.router")==="v3"?w.eval("S.point"):null,how:"decider",chosen,category:live,worst_usd:{luna:.001,sonnet:.01,opus:.05},recorded:{category:rec,confidence:.9,chosen:"luna"},live_decider:{category:live,confidence:.7,latency_ms:42.5,chosen,agree,same_model:chosen==="luna"},results:[{arm:chosen,usd:.002,ms:900,in:10,out:20,text:"hi",scored:true,pass:true}],session:{cap:1,spent:.002,calls:1}});
 let decider=true, disagree=false;
 w.post=async(path,body)=>{calls.push([path,body]); if(path.endsWith("/run")||path.endsWith("/route")){ if(body.live_decider){ return disagree?mk("opus","catA","catB",false):mk("luna","catA","catA",true);} return {router:body.router,how:"recorded",chosen:"luna",worst_usd:{luna:.001,opus:.05},results:[{arm:"luna",usd:.001,ms:5,in:1,out:1,text:"x",scored:false}],session:{cap:1,spent:0,calls:0}}; } return {}; };
 w.eval('S.live={armed:true,decider:true,cap:1,spent:0,calls:0}; S.mode="live"');
 w.renderItem(); await wait(300);
 let dec=doc.getElementById("livedec");
 ok(dec&&dec.checked&&!dec.disabled,"switch present, ON when the Decider is up");
 ok(/Classify with the local Decider \(live\)/.test(doc.getElementById("livedeclabel").textContent),"switch label");
 ok(!!doc.getElementById("livever")&&!!doc.getElementById("livepoint"),"version and parameter selectors present");
 ok(doc.querySelector("#livever option[value=v4]").disabled,"v4 disabled in the live selector");
 ok(doc.getElementById("livepoint").options.length===5&&doc.getElementById("livepoint").value==="L80","dial positions from the registry, L80 selected");
 ok(calls.some(c=>c[0]==="/api/live/route"&&c[1].live_decider===true),"preview sends live_decider true");
 ok(!!doc.getElementById("decpanel")&&/Recorded/.test(doc.getElementById("decpanel").textContent)&&/Live Decider/.test(doc.getElementById("decpanel").textContent),"side-by-side panel in the preview");
 ok(/42\.5 ms|43 ms|42 ms/.test(doc.getElementById("decpanel").textContent)||/ms/.test(doc.getElementById("decpanel").textContent),"Decider latency shown");
 ok(/agree/.test(doc.getElementById("decverdict").textContent)&&!/disagree/.test(doc.getElementById("decverdict").textContent),"agree verdict");
 ok(/v3 \/ L80 \/ live Decider \//.test(doc.getElementById("cfgline").textContent),"configuration line: "+doc.getElementById("cfgline").textContent);
 // run, disagree
 disagree=true; dec.dispatchEvent(new w.Event("change")); await wait(300);
 ok(/disagree/.test(doc.getElementById("decverdict").textContent)&&/live run used the live label/.test(doc.getElementById("decverdict").textContent)&&/recorded numbers/.test(doc.getElementById("decverdict").textContent),"disagree message");
 const btn=[...doc.querySelectorAll("button.btn.live")].find(b=>/Run this request live|Run again/.test(b.textContent)); btn.click(); await wait(300);
 const runCall=calls.filter(c=>c[0]==="/api/live/run").pop(); ok(runCall&&runCall[1].live_decider===true&&runCall[1].router==="v3"&&runCall[1].point==="L80","run body carries live_decider, router, point");
 ok(doc.querySelectorAll("#decpanel").length>=1&&/Live result/.test(doc.body.textContent),"result shows the panel and the live answer");
 // switch OFF
 dec.checked=false; dec.dispatchEvent(new w.Event("change")); await wait(300);
 ok(calls.filter(c=>c[0]==="/api/live/route").pop()[1].live_decider===false,"OFF sends live_decider false (recorded label)");
 ok(!doc.getElementById("decpanel"),"no side-by-side panel when OFF");
 // decider down
 w.eval('S.live.decider=false'); w.renderItem(); await wait(200);
 dec=doc.getElementById("livedec"); ok(dec.disabled&&!dec.checked&&/routing-demo decider start/.test(doc.getElementById("livedeclabel").textContent),"Decider down: OFF, disabled, reason shown");
 ok(calls.filter(c=>c[0]==="/api/live/route").pop()[1].live_decider===false,"Decider down sends false");
 // selectors stay in sync with the global selector
 w.eval('S.live.decider=true'); const id0=w.eval("S.seq[S.k].id");
 const vs=doc.getElementById("livever"); vs.value="v2"; vs.dispatchEvent(new w.Event("change")); await wait(1500);
 ok(w.eval("S.router")==="v2"&&doc.querySelector("#verseg [aria-pressed=true]").dataset.v==="v2","live selector changes the global version");
 ok(w.eval("S.seq[S.k].id")===id0,"same request kept after the version change");
 ok(doc.getElementById("livever").value==="v2"&&doc.getElementById("livepoint").disabled&&/frozen tier map/.test(doc.getElementById("livepoint").textContent),"live selectors follow: v2, mapping not selectable");
 doc.querySelector("#verseg button[data-v=v3]").click(); await wait(1500);
 ok(doc.getElementById("livever").value==="v3"&&!doc.getElementById("livepoint").disabled,"global selector changes the live selector");
 const ps=doc.getElementById("livepoint"); ps.value="L60"; ps.dispatchEvent(new w.Event("change")); await wait(1500);
 ok(w.eval("S.point")==="L60"&&doc.getElementById("dialrange").value==="1"&&w.eval("S.seq[S.k].id")===id0,"dial position syncs with the dial and keeps the request");
 doc.querySelector("#verseg button[data-v=v1]").click(); await wait(1500);
 ok(/real routed run/.test(doc.getElementById("verstatus").textContent)&&/Superseded by v3/.test(doc.getElementById("verstatus").textContent)&&/not selectable/.test(doc.getElementById("verstatus").textContent),"v1 status text in the version panel");
 vs.value; doc.querySelector("#verseg button[data-v=v3]").click(); await wait(1200);
 // static: switch unavailable
 vs.value; doc.getElementById("livever").value="static"; doc.getElementById("livever").dispatchEvent(new w.Event("change")); await wait(1500);
 dec=doc.getElementById("livedec"); ok(dec.disabled&&/no classification|Static/.test(doc.getElementById("livedeclabel").textContent),"static: switch disabled with reason");
 console.log("ERRORS:",errs.length,errs.slice(0,5)); if(errs.length) process.exitCode=1; process.exit(process.exitCode||0);
})();
