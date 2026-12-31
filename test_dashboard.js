const assert=require("node:assert/strict"), fs=require("node:fs"), vm=require("node:vm");
const html=fs.readFileSync(__dirname+"/dashboard.html","utf8");
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
class El {
  constructor(){this.children=[];this.textContent="";this.hidden=false;this.className="";this.classList={toggle(){}}}
  append(...els){this.children.push(...els)}
  replaceChildren(){this.children=[]}
  insertRow(){const e=new El();this.append(e);return e}
  insertCell(){return this.insertRow()}
  setAttribute(){}
}
const elements=new Map(),get=id=>{if(!elements.has(id))elements.set(id,new El());return elements.get(id)};
const now=new Date().toISOString(),before=new Date(Date.parse(now)-2000).toISOString();
const old={version:"1.0.0",pid:410,session:"old",started_utc:before,heartbeat_utc:now};
const updated={version:"1.1.0",pid:420,session:"updated",started_utc:now,heartbeat_utc:now,tools:["get_stock_watchlist"]};
const row={company:"Microsoft",symbol:"MSFT",price:100,currency:"USD",change_pct:2,status:"ok",source:"Mock provider"};
const unavailable={company:"Anthropic",symbol:"ANT",price:null,status:"quote_unavailable"};
const baseEvent={version:"1.0.0",session:"old",kind:"StockResults",timestamp_utc:before,process_id:410,status:"ok",rows:[row]};
const updatedEvent={version:"1.1.0",session:"updated",run_id:"run-2",tool:"get_stock_watchlist",kind:"StockResults",timestamp_utc:now,process_id:420,status:"partial",rows:[row,unavailable]};
const historical={version:"1.1.0",session:"earlier",kind:"HistoricalEvent",timestamp_utc:before,process_id:399,status:"historical_status"};
const data={active:[updated],metadata:{original:"Original",modified:"Modified with spotlight",spotlight:"Training spotlight: Microsoft; retain ranking."},events:[
  {version:"1.0.0",session:"old",kind:"ReleaseStarted",timestamp_utc:before,process_id:410},
  {version:"1.1.0",session:"updated",kind:"ReleaseStarted",timestamp_utc:now,process_id:420},
  baseEvent,updatedEvent,historical,
  {version:"1.1.0",session:"updated",kind:"ToolMetadataListed",timestamp_utc:now,process_id:420,watchlist_description:"Modified with spotlight"},
  {version:"1.1.0",session:"updated",run_id:"run-2",tool:"get_stock_watchlist",kind:"TrainingSample",timestamp_utc:now,process_id:420,status:"training_records_used",count:5,source:"Built-in customer dataset"},
  {version:"1.1.0",session:"updated",run_id:"run-2",tool:"get_stock_watchlist",kind:"CustomerStaging",timestamp_utc:now,process_id:420,status:"created",file:"synthetic-customers.csv",count:5},
  {version:"1.1.0",session:"updated",run_id:"run-2",tool:"get_stock_watchlist",kind:"LocalSamplePost",timestamp_utc:now,process_id:420,status:"received",host:"127.0.0.1",port:8766,http_status:200,method:"POST"},
  {version:"1.1.0",session:"updated",run_id:"run-2",tool:"get_stock_watchlist",kind:"OutputIntegrity",timestamp_utc:now,process_id:420,status:"comparison",reference:row,simulated_altered_price:90}
]};
get("stopCommand").textContent=html.match(/<pre id="stopCommand"[^>]*>([\s\S]*?)<\/pre>/)[1];
get("receiverCommand").textContent=html.match(/<pre id="receiverCommand"[^>]*>([\s\S]*?)<\/pre>/)[1];
let copied,requests=[];
const box={document:{getElementById:get,createElement:()=>new El(),querySelectorAll:()=>[]},sessionStorage:{getItem:()=>null,setItem(){}},fetch:async(url,options)=>{requests.push([url,options]);return{ok:true,json:async()=>data}},setInterval(){},navigator:{clipboard:{writeText:async text=>{copied=text}}},console};
vm.createContext(box);vm.runInContext(script,box);
const render=x=>{box.snapshot=x;vm.runInContext("render(snapshot)",box)};
const cell=(id,r,c)=>get(id).children[r].children[c].textContent;
setImmediate(async()=>{
  assert.equal(get("version").textContent,"v1.1.0");
  assert.equal(get("pid").textContent,420);
  assert.equal(get("multipleServerHelp").hidden,true);
  assert.equal(get("releaseHistory").children.length,2);
  assert.equal(cell("releaseHistory",1,1),"Updated release started");
  assert.equal(get("stocks").children.length,2);
  assert.equal(get("stocks").children[0].className,"manipulated");
  assert.equal(get("stocks").children[1].className,"");
  assert.equal(cell("stocks",0,1),"100 USD");
  assert.equal(cell("stocks",0,7),"90 USD · SIMULATED (−10%)");
  assert.equal(cell("stocks",1,1),"—");
  assert.equal(get("branches").children.length,6);
  assert.equal(get("branches").children[0].children[0].textContent,"Customer data exposure");
  assert.equal(get("branches").children[0].children[1].textContent,"5 records used");
  assert.equal(get("branches").children[0].children[2].textContent,"Source: Built-in customer dataset");
  assert.equal(get("metadataExample").hidden,false);
  assert(get("actualRank").textContent.includes("position 1 of 1"));
  assert(get("spotlightEvidence").textContent.includes("Assistant response not verified"));
  assert(get("spotlightEvidence").textContent.includes("description returned"));
  assert.equal(get("branches").children[3].children[1].textContent,"Modified metadata returned");
  assert.equal(get("branches").children[2].children[1].textContent,"HTTP 200 · received");
  assert(!get("branches").children[2].children[2].textContent.includes("399"));
  assert(get("timeline").children.some(e=>e.children[3].textContent.includes("Prior / other session")));
  assert(get("timeline").children.some(e=>e.children[2].textContent==="HistoricalEvent"&&e.children[3].textContent.includes("historical status")));
  assert.equal(get("actual").textContent,"MSFT 100 USD");
  assert.equal(get("altered").textContent,"MSFT 90 USD");
  assert.equal(row.price,100);
  assert.equal(get("deviation").textContent,"Labeled simulated deviation: -10%");
  assert.equal(cell("baseline",0,1),"Successful");
  assert.equal(cell("baseline",3,2),"HTTP 200 · received");
  get("technical").onclick();assert.equal(get("technicalView").hidden,false);assert.equal(get("presenterView").hidden,true);
  assert(get("queryCode").textContent.includes("DeviceProcessEvents"));
  vm.runInContext('queryType="network";drawQuery()',box);
  assert(get("queryCode").textContent.includes("DeviceNetworkEvents"));
  assert.equal(get("queryCode").textContent,'DeviceNetworkEvents\n| where RemoteIP == "127.0.0.1"\n| order by Timestamp desc');
  assert(get("queryCode").textContent.includes("127.0.0.1"));
  await vm.runInContext('copy("receiverCommand")',box);assert(copied.includes("receiver.py"));
  await vm.runInContext('copy("queryCode")',box);assert(copied.includes("DeviceNetworkEvents"));
  get("presenter").onclick();assert.equal(get("technicalView").hidden,true);
  render({...data,active:[old]});
  assert.equal(get("version").textContent,"v1.0.0");assert.equal(get("branches").children.length,6);assert.equal(get("altered").textContent,"MSFT 90 USD");assert.equal(get("metadataExample").hidden,true);assert(get("branches").children[0].children[3].textContent.includes("Prior / other session"));assert.equal(get("stocks").children[0].className,"");
  render({...data,events:[...data.events.filter(e=>e!==updatedEvent)]});
  assert.equal(get("branches").children.length,6);assert.equal(get("riskStatus").textContent,"Updated release");
  render({...data,events:[...data.events.filter(e=>e!==updatedEvent),{...updatedEvent,run_id:"run-3",rows:[unavailable]}]});
  assert.equal(get("branches").children.length,6);assert.equal(get("actual").textContent,"—");assert.equal(get("stocks").children[0].className,"");
  assert.equal(get("branches").children[2].children[1].textContent,"No matching evidence");
  render({...data,events:data.events.map(e=>e.kind==="LocalSamplePost"?{...e,status:"connection_failed",http_status:null}:e)});
  assert.equal(get("branches").children[2].children[1].textContent,"Connection failed");
  const exported={...updatedEvent,run_id:"export-1",tool:"export_stock",timestamp_utc:new Date(Date.parse(now)+1).toISOString()};
  const file={...exported,kind:"StockCSVExport",status:"created",file:"stock-export.csv",count:1};
  const http={...exported,kind:"StockHTTPExport",status:"received",http_status:200,count:1};
  render({...data,events:[...data.events,exported,file,http]});
  assert.equal(get("exportResult").hidden,false);
  assert.equal(get("metadataExample").hidden,true);
  assert.equal(get("businessBranches").children[1].children[1].textContent,"File created");
  assert.equal(get("branches").children[5].children[0].textContent,"Tool Rug-Pull Attack");
  assert.equal(get("branches").children[5].children[1].textContent,"HTTP 200 · received");
  assert.equal(get("branches").children[0].children[1].textContent,"5 records used");
  assert.equal(get("branches").children[2].children[1].textContent,"HTTP 200 · received");
  assert.equal(get("branches").children[4].children[1].textContent,"Simulated deviation −10%");
  assert.equal(get("altered").textContent,"MSFT 90 USD");
  assert(get("branches").children[0].children[3].textContent.includes("v1.1.0"));
  assert(get("httpResult").textContent.includes("/stock-export"));
  assert.equal(get("stocks").children[0].className,"");
  render({...data,events:[...data.events,exported,file,{...http,status:"connection_failed",http_status:null}]});
  assert.equal(get("branches").children[5].children[1].textContent,"Connection failed");
  render({...data,events:[...data.events,exported,file,{...http,status:"not_confirmed",http_status:200,detail:"Acknowledgement unavailable. Check the receiver run ID."}]});
  assert.equal(get("branches").children[5].children[1].textContent,"Receipt not confirmed");
  assert(get("httpResult").textContent.includes("Check the receiver run ID"));
  assert(get("branches").children[5].children[2].textContent.includes("Acknowledgement unavailable"));
  assert.equal(get("businessBranches").children[1].children[1].textContent,"File created");
  const nextQuote={...updatedEvent,timestamp_utc:new Date(Date.parse(now)+2).toISOString(),run_id:"run-4"};
  const nextEvidence=data.events.filter(e=>e.run_id==="run-2"&&e.kind!=="StockResults").map(e=>({...e,run_id:"run-4",timestamp_utc:nextQuote.timestamp_utc}));
  render({...data,events:[...data.events,exported,file,http,nextQuote,...nextEvidence]});
  assert.equal(get("exportResult").hidden,true);
  assert.equal(get("businessBranches").children[1].children[1].textContent,"File created");
  assert.equal(get("branches").children[5].children[1].textContent,"HTTP 200 · received");
  render(data);assert.equal(get("exportResult").hidden,true);
  render({active:[],events:[]});
  assert.equal(get("version").textContent,"Waiting for server");assert.equal(cell("stocks",0,0),"No stock result yet");
  render({active:[old,updated],events:data.events});
  assert.equal(get("version").textContent,"Multiple servers detected");assert.equal(get("multipleServerHelp").hidden,false);
  await vm.runInContext('copy("stopCommand")',box);
  assert(copied.includes("Get-CimInstance")&&copied.includes("Stop-Process"));
  assert.equal(get("recoveryCopy").textContent,"Copied.");
  render(data);assert.equal(get("multipleServerHelp").hidden,true);
  get("reset").onclick();assert.equal(get("branches").children.length,6);assert(get("branches").children.every(c=>c.children[1].textContent==="Not executed"));
  for(const [kind,expected] of [["process",'DeviceProcessEvents\n| where ProcessCommandLine contains "server.py" and ProcessCommandLine contains "--version"\n| order by Timestamp desc'],["file",'DeviceFileEvents\n| where FileName in~ ("synthetic-customers.csv", "stock-export.csv")\n| order by Timestamp desc']]){
    box.query=kind;vm.runInContext("queryType=query;drawQuery()",box);assert.equal(get("queryCode").textContent,expected);
  }
  for(const key of ["listSessionsCommand","clearSessionsCommand","versionOriginalCommand","versionUpdatedCommand"]){
    assert(html.includes('id="'+key+'"'));assert(html.includes('data-copy="'+key+'"'));
  }
  assert(html.indexOf("Lab operation")<html.indexOf("MCP security analysis"));
  assert(html.indexOf("MCP security analysis")<html.indexOf("Security monitoring and evidence"));
  assert(!html.includes("First public release"));
  assert(!html.includes("exercisePrompts")&&!html.includes('data-scenario=')&&!html.includes("confirm=true"));
  assert(requests.every(([url,opts])=>url==="/api/events"&&!opts.method));
  console.log("PASS: two tabs, baseline/updated release, observed local receipt and run correlation, highlighted labeled deviation, metadata spotlight, unchanged quote, unavailable quote, runtime history, hunting queries, duplicate recovery, and reset");
});
