// ---- a change: what was asked, and what the same tests do with the old and with the new code

const SOURCES = { you: ["person", "From the request"], rule: ["person", "From a rule"], code: ["code", "From the code"], assumed: ["assumed", "Assumed: check it"], "": ["assumed", "No source"] };
const sourced = (x) => el(`span.src.${SOURCES[x.source][0] === "assumed" ? "guess" : SOURCES[x.source][0]}`, { title: x.from || SOURCES[x.source][1] }, x.source === "you" ? "asked for" : x.source === "rule" ? `rule ${x.from}` : x.source === "code" ? "from the code" : x.source === "assumed" ? "assumed" : "no source");
/** The tests that a line names, with how each of them ended just now. */
const bare = (says) => says.replaceAll("`", "");
const proofs = (x) => x.tests.map((t) => { const how = D.review.results[t]; return el(`span.small.${how === "passed" ? "good" : "bad"}`, { style: "margin-right:10px" }, icon(how === "passed" ? "past" : "close"), ` ${t.split("::")[1].replace(/^test_([a-z]+\d+_)?/, "").replaceAll("_", " ")}: ${how || "not run"}`); });
const assumedFirst = (rows) => [...rows].sort((a, b) => (b.source === "assumed" || !b.source) - (a.source === "assumed" || !a.source));

/** One route with the old and the new code, side by side. */
function versions(w) {
  const cell = (name, x) => (x.result === "not run" ? el("div.off", {}, el("h3", {}, name), el("p", {}, "It couldn't run: what this test needs wasn't there")) : el(`div${x.differs || x.result !== "passed" ? ".off" : ""}`, {}, el("h3", {}, name), x.result === "passed" ? el("p", {}, x.ends || "Nothing") : el("p.bad", {}, `The test ${x.result}. ${x.why}`), x.differs ? el("p.bad.small", {}, icon("breaks"), " ", x.differs) : "", x.there ? el("p.soft.small", {}, `Really there afterwards: ${x.there}`) : ""));
  return el("div.card.room", {}, el("h3", {}, wayName(w)), el("div.two", {}, cell("Before", w.was), cell("Now", w.now)),
    w.gone.map((x) => el("p.small", { style: "overflow-wrap:anywhere" }, el("b.bad", {}, "− log "), x)), w.added.map((x) => el("p.small", { style: "overflow-wrap:anywhere" }, el("b.good", {}, "+ log "), x)),
    w.was.ends === w.now.ends && w.was.result === w.now.result && !w.added.length && !w.gone.length ? el("p.soft.small", {}, "The answer is the same. It gets there another way.") : "", walk(w));
}
const wayName = (w) => `${cap(w.scenario)}: ${w.title.charAt(0).toLowerCase() + w.title.slice(1)}`;
const walk = (w, says = D.review.name ? "Walk through it as it is today" : "Walk through it") => { const i = D.scenarios.findIndex((s) => s.routes.some((r) => r.test === w.test)); return i < 0 ? el("span", {}, says) : el("button.more", { on: () => go({ view: "play", scenario: i, route: D.scenarios[i].routes.findIndex((r) => r.test === w.test), step: 0 }) }, says); };
function sixFields(c) {
  const rows = Object.entries(c.fields).filter(([name]) => name !== "Examples");
  return [el("h2.sect", {}, "What was asked, and how it was understood"), el("div.card.room", {}, el("p.warn.small", {}, "These lines were written down, by a person or an AI. Nobody has confirmed them, and they don't show what happened. The runs above do."), el("p.big", {}, `“${c.request}”`),
    c.examples.length ? [el("h3", {}, "Examples"), el("table", {}, heads("", "Given", "When", "Then", "Shown by"), c.examples.map((x) => el("tr", {}, el("td", {}, icon(x.kind)), el("td", {}, x.given), el("td", {}, x.when), el("td", {}, bare(x.then), " ", sourced(x)), el("td", {}, proofs(x)))))] : "",
    rows.map(([name, lines]) => [el("h3", {}, name), assumedFirst(lines).map((x) => el("p", {}, bare(x.says), " ", sourced(x), " ", proofs(x)))]))];
}
function reviewDetails() {
  const v = D.review, c = v.change, other = v.ways.filter((w) => w.other), shaky = v.ways.filter((w) => w.varies), same = v.ways.filter((w) => !w.other && !w.varies), all = v.files.reduce((n, f) => n + f.more + f.less, 0);
  const place = (a) => { const f = a.fault; return el("p", {}, stateMark(a.is === "gone" ? "open" : !a.tests.length ? "untested" : f?.by ? "proven" : "weak"), " ", a.is === "gone" ? "Gone: " : "New: ", el("b", {}, a.fn), el("span.code", {}, " · "+a.file+":"+a.line), ` · ${a.says}. `, el("span.soft", {}, a.asks.map((q) => H().asks[q]?.name.toLowerCase() || q).join(", "), a.is === "gone" ? "" : !a.tests.length ? ". No test goes here" : f?.by ? `. Test failed on a deliberate edit: ${f.by.split("::").at(-1)}` : `. No failing test recorded for this edit`)); };
  const list = (ways) => el("ul", {}, ways.map((w) => el("li", {}, walk(w, wayName(w)))));
  return [v.about ? el("p.warn", {}, v.about) : "", el("p.soft.small", { style: "margin-bottom:10px" }, `Made ${v.when} from commit ${v.head}, compared with ${v.base}. Test results are local snapshots.`),
    el("h1", {}, c?.title || (!v.ways.length ? "Change review" : other.length ? `${other.length} of ${v.ways.length} routes go another way now` : "No consistent route change observed")),
    el("div.card.room",{},el("h2",{},"Project health"),
      el("p",{},v.ways.length+" scenario routes compared · "+v.look.length+" review findings"),
      el("button.main",{on:()=>goHealth()},"Explore component health"),
      D.interactiveReview?el("button.main",{style:"margin:8px",disabled:!!busy,on:()=>ask({review:true})},busy||"Run all review tests"):
        el("div",{},el("p.soft",{},"Saved snapshot · Start a live review in the project to rerun both suites. Include the same trusted reviewer file with --extra-tests."),
          el("code",{},"python -m tellback review "+v.base+" --interactive"))),
    v.look.length ? el("div.card.room", {}, el("h3", {}, "Look at this first"), v.look.map((x) => el("p", {}, el(`span.${x.kind === "bad" ? "bad" : "warnt2"}`, {}, icon("breaks")), " ", x.says))) : "",
    el("h2.sect", {}, !v.ways.length ? "No scenario routes compared" : shaky.length ? `Routes · ${shaky.length} unstable` : other.length ? `What goes another way now (${other.length} of ${v.ways.length} routes)` : `All ${v.ways.length} routes go the same way as before`), other.map(versions),
    same.length && other.length ? el("details.card.room", {}, el("summary", {}, `${same.length} routes go the same way as before`), list(same)) : "",
    shaky.length ? el("details.card.room", {}, el("summary", {}, `${shaky.length} ${shaky.length > 1 ? "routes differ" : "route differs"} from run to run, so ${shaky.length > 1 ? "they say" : "it says"} nothing about this change`), list(shaky)) : "",
    c ? sixFields(c) : el("p.warn", { style: "margin-top:20px" }, "Missing: what was asked. This change came without the six fields, so nothing here says what somebody wanted, or what was assumed."),
    v.asks.length ? [el("h2.sect", {}, "Changed conditions and mutation checks"), el("div.card.room", {}, some(v.asks.map(place), 8))] : "",
    el("h2.sect", {}, `Where it was changed (${v.files.length} files, ${all} lines)`), el("div.card.room", {}, some(v.parts.map((p) => { const st = D.stations[p.id]; return el("details", {}, el("summary", {}, st ? icon(st.area) : "", el("b", {}, ` ${st?.name || p.id}`), el("span.soft", {}, `: ${[p.code ? `${p.code} lines of code` : "", p.tests ? `${p.tests} of tests` : "", p.words ? `${p.words} other lines` : ""].filter(Boolean).join(", ")}`)), el("ul", {}, p.files.map((f) => el("li.code", {}, f)))); }), 10)),
    el("details.soft.small", { style: "margin-top:18px" }, el("summary", {}, "What this page can't tell"), el("ul", {}, ["Whether the request is really what the person said.", "Whether an example proves its line. Open the test and look.", "What no test plays. A change there shows only as changed files.", "Who approved it. That happens where the code is merged."].map((x) => el("li", {}, x))))];
}

/** Match full runner IDs. A missing observation is never a pass. */
function testDelta(e) {
  const counts = (side, status) => side.cases.filter(x => !status || x.status === status).length;
  const complete = e.base.complete && e.head.complete;
  const rows = [], waiting = new Map();
  for (const b of e.base.cases) {
    const row = {id:b.id, b};
    rows.push(row);
    if (!waiting.has(b.id)) waiting.set(b.id, []);
    waiting.get(b.id).push(row);
  }
  for (const h of e.head.cases) {
    const row = waiting.get(h.id)?.shift();
    if (row) row.h = h;
    else rows.push({id:h.id,h});
  }
  const relevant = r => [r.b,r.h].some(x => x?.hits.length || x?.edited);
  const failed = r => r.h?.status === "failed";
  const changed = r => r.b?.status !== r.h?.status;
  const fixes = rows.filter(r => r.b?.status === "failed" && r.h?.status === "passed");
  const worse = rows.filter(r => r.b?.status === "passed" && failed(r));
  const problem = e.probe && counts(e.probe,"failed");
  const tile = ([label,status]) => {
    const a = counts(e.base,status), b = counts(e.head,status);
    return el("div", {}, el("div.small.soft",{},label),
      el("strong",{style:"font-size:1.24rem"},a," → ",b),
      el("div.small",{},b===a?"Unchanged":(b>a?"+":"")+(b-a)));
  };
  const detail = (name,x) => !x ? el("p.soft",{},name+" · no record") :
    el("div",{},el("b",{},name+" · "+x.status+" · "+x.seconds+" s"),
      x.edited ? " · test file changed" : "",
      x.hits.length ? x.hits.map(([path,lines,child]) =>
        el("div.code",{},path+" · "+lines+(child?" (child process)":""))) :
        el("div.soft",{},"No changed lines observed"));
  const line = ({id,b,h},probe=false) => el("details",{style:"padding:9px 0;border-top:1px solid #8883"},
    el("summary",{},el(h?.status==="failed"?"b.bad":"b",{},probe?h.status:
      (b?.status||"—")+" → "+(h?.status||"—")), "   ", el("span",{},caseTitle(id))), el("div.code",{},id),
    probe?"":detail("Base",b),detail("Head",h));
  const search = el("input",{type:"search",placeholder:"Find a case or changed file","aria-label":"Search test evidence",style:"min-width:0;flex:1;padding:9px"});
  const filters = [
    ["All cases",()=>true],["Change-related",relevant],["Different result or presence",changed],
    ["Head failures",failed],["Head only",r=>!r.b],["Base only",r=>!r.h],
    ["Skipped on head",r=>r.h?.status==="skipped"]
  ];
  const select = el("select",{"aria-label":"Filter test evidence",style:"padding:8px;max-width:100%"},
    filters.map(([name,test])=>el("option",{},name+" ("+rows.filter(test).length+")")));
  const list = el("div");
  rows.sort((a,b)=>Number(failed(b))-Number(failed(a)) || Number(changed(b))-Number(changed(a)) ||
    Number(relevant(b))-Number(relevant(a)) || a.id.localeCompare(b.id));
  function show(n=15) {
    const q = search.value.toLowerCase().trim();
    const found = rows.filter(filters[select.selectedIndex][1]).filter(r=>
      [r.id,caseTitle(r.id),...[r.b,r.h].flatMap(x=>x?.hits.map(hit=>hit[0])||[])].some(t=>t.toLowerCase().includes(q)));
    list.replaceChildren(el("p.soft.small",{},Math.min(n,found.length)+" of "+found.length+" matching cases"),
      ...found.slice(0,n).map(r=>line(r)));
    if (found.length>n) list.append(el("button",{on:()=>show(found.length)},"Show all "+found.length));
  }
  search.addEventListener("input",()=>show());
  select.addEventListener("change",()=>show());
  show();
  function download() {
    const {base,head,when} = D.review;
    const url = URL.createObjectURL(new Blob([JSON.stringify({base,head,when,evidence:e}, null, 2)],{type:"application/json"}));
    el("a",{href:url,download:"test-evidence-"+head+".json"}).click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return el("div.card.room",{style:"overflow-wrap:anywhere;margin:18px 0"},
    el("h2",{},"Test health · base → head"),
    complete?"":el("p.bad",{},"Incomplete comparison. Counts include only returned records."),
    el("div",{style:"display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:14px;margin:18px 0"},
      [["Reported",""],["Passed","passed"],["Failed","failed"],["Skipped","skipped"]].map(tile)),
    el("p",{},worse.length+" passed → failed · "+fixes.length+" failed → passed · "+
      rows.filter(r=>!r.b).length+" head only · "+rows.filter(r=>!r.h).length+" base only"),
    e.probe ? el("div",{style:"margin:18px 0;padding:12px;border:1px solid #8885;border-radius:10px"},
      el("h3",{},"Independent checks · head only"),
      el(problem||!e.probe.complete?"p.bad":"p",{},problem+" failed out of "+counts(e.probe)+
        " reported. Excluded from suite totals."+(e.probe.complete?"":" Incomplete run.")),
      e.probe.cases.map(h=>line({id:h.id,h},true))) : "",
    el("details",{},el("summary",{},"Scope and limitations"),
      [e.base,e.head].map((x,i)=>el("p",{},(i?"Head":"Base")+" · "+(x.complete?"finished":"incomplete")+" · "+x.suite.join(", "))),
      e.borrowed.length?el("p.warn",{},"Using supplied project metadata for "+e.borrowed.join(", ")):"",
      el("p",{},"Each revision ran its configured suite. A matching ID can have different assertions. Renames can appear on one side only. Times are per test phase as reported by the runner. No CI, performance or security verdict is implied.")),
    el("h3",{style:"margin-top:20px"},"Test evidence"), el("button.main",{on:download},"Download results · JSON"),
    el("p.soft.small",{},"Change-related cases reached an edited line or belong to an edited test file. Expand a result for line numbers on each revision. Execution alone cannot prove an assertion."),
    el("div",{style:"display:flex;flex-wrap:wrap;gap:8px;margin:12px 0"},select,search),list);
}

function caseTitle(id) {
  const name = id.split("::").at(-1).replace(/^test_([a-z]+\d+_)?/, "").replaceAll("_"," ");
  return (name.charAt(0).toUpperCase()+name.slice(1)).replace("["," · ").replace(/]$/, "");
}

function changeMap(v) {
  const e = v.evidence;
  const touching = (side,path) => side.cases.filter(t=>t.hits.some(hit=>hit[0]===path));
  const fileNode = f=>{
    const path=f.file, patch=v.patches[path];
    const before=touching(e.base,path), after=touching(e.head,path);
    const cases = after.map(t=>el("li",{},t.status+" · "+caseTitle(t.id),el("div.code",{},t.id)));
    const blocks = patch.split(/(?=^@@ -)/m).filter(x=>x.startsWith("@@"));
    const changes = blocks.map(block=>{
      const [header,...lines] = block.trimEnd().split("\n");
      const [,start,count,context] = header.match(/\+(\d+)(?:,(\d+))? @@(.*)/);
      const end = Number(start)+Number(count ?? 1);
      const reached = after.filter(t=>t.hits.some(([file,spans])=>file===path &&
        spans.split(", ").some(span=>{
          const [lo,hi=lo]=span.split("-").map(Number);
          return lo<end && hi>=Number(start);
        })));
      const declaration = lines.find(x=>/^\+\s*(?:async )?(?:def|class|function) /.test(x));
      const title = declaration?.slice(1).trim() || context.trim() || "Edited lines";
      return el("details",{style:"padding:8px 0"},
        el("summary",{},title.startsWith("def test_") ? caseTitle(title.slice(4).split("(")[0]) : title,
          el("div.soft.small",{},header.split("@@")[1]+" · "+reached.length+" head tests reached added lines")),
        el("pre",{style:"overflow:auto;max-height:52vh;font:12px/1.6 monospace"},
          lines.map(x=>el("div",{style:"background:"+(x.startsWith("+")?"#39b97620":x.startsWith("-")?"#ef505020":"transparent")},x||" "))),
        reached.map(t=>el("details",{},el("summary",{},t.status+" · "+caseTitle(t.id)),el("div.code",{},t.id))));
    });
    return el("details",{style:"padding:9px 0;border-top:1px solid #8884"},
      el("summary",{},el("b",{},path),"   +"+f.more+" −"+f.less,
        el("div.soft.small",{},before.length+" → "+after.length+" tests reached edited lines")),
      changes.length?changes:el("pre",{},patch||"Patch unavailable"));
  };
  const rules=[];
  for(const [path,patch] of Object.entries(v.patches)){
    const old=new Map();
    for(const line of patch.split("\n")){
      const match=line.match(/^([-+])\|\s*([A-Za-z]+-\d+)\s*\|([^|]+)\|/);
      if(!match) continue;
      const [,sign,key,raw]=match, wording=raw.trim();
      if(sign==="-") old.set(key,wording);
      else if(old.has(key) && old.get(key)!==wording)
        rules.push(el("div",{style:"margin:16px 0"},el("b",{},key+" · "+path),
          el("p.soft",{},"Before · "+old.get(key)),
          el("p",{},"After · ",wording.startsWith(old.get(key))?["Same default. ",el("b",{},wording.slice(old.get(key).length).trim())]:wording)));
    }
  }
  const baseIds = new Set(e.base.cases.map(t=>t.id));
  const headIds = new Set(e.head.cases.map(t=>t.id));
  const edited = new Set(v.editedCases);
  const added = e.head.cases.filter(t=>!baseIds.has(t.id));
  const modified = e.head.cases.filter(t=>baseIds.has(t.id) && edited.has(t.id.split("[")[0]));
  const removed = e.base.cases.filter(t=>!headIds.has(t.id));
  const failures = e.probe?.cases.filter(t=>t.status==="failed") || [];
  const pill = (tone,text)=>el("span.tagx."+tone,{},text);
  const row = t=>el("details.caseRow",{},el("summary",{},pill(t.status==="passed"?"pass":"fail",t.status), " ",caseTitle(t.id)),
    el("div.code",{},t.id),t.hits.map(([file,lines])=>el("div.soft.small",{},file+" · "+lines)));
  const group = (name,tests)=>el("details.caseGroup",{},el("summary",{},name+" · "+tests.length),tests.map(row));
  const panel = el("div.panelx");
  const nodes=[];
  const branches=v.parts.map(part=>{
    const station=D.stations[part.id];
    const members=v.files.filter(f=>part.files.includes(f.file));
    const touches=t=>t.hits.some(([path])=>part.files.includes(path));
    const failed=failures.filter(touches);
    const local=t=>part.files.includes(t.id.split("::")[0]);
    const fresh=added.filter(local), edits=modified.filter(local);
    const name=station?.name||part.id;
    const count=e.head.cases.filter(touches);
    const branch=el("div",{},el("h3",{},name+" · "+members.length+(members.length===1?" file":" files")),
      station?.says?el("p",{},station.says):"",
      failed.map(row),group("New cases in this area",fresh),group("Edited cases in this area",edits),
      group("Existing cases reaching edits",count.filter(t=>baseIds.has(t.id))),
      el("h3",{style:"margin-top:18px"},"Files and line changes"),members.map(fileNode));
    const node=el("button.branchx",{"aria-pressed":"false",on:()=>{
      nodes.forEach(n=>n.setAttribute("aria-pressed",String(n===node)));
      panel.replaceChildren(branch);
    }},el("div.topx",{},icon(station?.area||"part",{width:24,height:24}),el("b",{},name)),
      el("div.soft.small",{},station?.area||part.id," · "+members.length+(members.length===1?" file":" files")),
      el("div.barsx",{},["code","tests","words"].map(k=>el("span."+k,{style:"flex:"+part[k]+" 1 0"}))),
      el("div.small",{},part.code+" code · "+part.tests+" test · "+part.words+" other"),
      el("div.small",{},fresh.length+" new cases · "+edits.length+" edited"),
      failed.length?pill("fail",failed.length+" reviewer failures"):pill("neutral",count.length+" cases reached edits"));
    nodes.push(node);
    return node;
  });
  nodes[0]?.click();
  return el("section.card.room.prmap",{},
    el("h2",{},"Changed areas"),
    el("details",{},el("summary",{},"Compare test definitions"),group("Head only",added),group("Modified Python definitions",modified),group("Base only",removed)),
    rules,

    el("div.rootx",{},v.files.length+" files changed   ·   +"+v.files.reduce((n,f)=>n+f.more,0)+"   −"+v.files.reduce((n,f)=>n+f.less,0)),
    el("div.nodesx",{},branches),
    el("p.soft.small",{},"Edited lines by type  ·  Blue code  ·  Green tests  ·  Amber documentation and other files"),
    panel);
}

function boundaryDiagram(v) {
  const changed = new Set(v.parts.map(p=>p.id));
  const names = id=>D.stations[id]?.name||id;
  const roleByFile=new Map((D.inventory||[]).map(([file,,role])=>[file,role]));
  const badge = id=>el("button.peer",{"data-edited":changed.has(id),title:id,
    on:()=>D.stations[id]?part(id):toast(id)},changed.has(id)?"◆ ":"",names(id));
  const cards=[];
  for (const {file} of v.files) {
    const before=v.priorBoundaries?.[file], after=D.boundaries?.[file];
    if (!after && !before?.source) continue;
    const current=after||before;
    const delta=(a,b)=>a.filter(x=>!b.includes(x));
    const previous=before?.provides||[], next=after?.provides||[];
    const oldPeers=before?.consumers||[], peers=after?.consumers||[];
    const list=(items)=>items.flatMap(s=>s.split(/,\s*(?![^()]*\))/));
    const added=delta(list(next),list(previous)), removed=delta(list(previous),list(next));
    const probe=v.evidence.probe?.cases.filter(t=>t.status==="failed" &&
      t.hits.some(([path])=>v.parts.find(p=>p.id===current.provider)?.files.includes(path)))||[];
    const show=(label,values,tone)=>values.length?el("p",{},el("b."+tone,{},label+" · "),values.join(", ")):"";
    cards.push(el("article.boundaryCard",{},
      el("h3",{},names(current.provider)+" · "+(roleByFile.get(file)||"removed file")),
      el("div.soft.small",{},file),
      el("div.exchange",{},el("div",{},el("div.soft.small",{},"Provider"),badge(current.provider)),
        el("div",{},el("div.soft.small",{},"Published surface"),el("b",{},added.length||removed.length?"Changed":"Review edits")," →"),
        el("div",{},el("div.soft.small",{},"Declared consumers · "+peers.length),
          peers.length?peers.map(badge):"Unspecified")),
      show("Added",added,"good"),show("Removed",removed,"bad"),
      show("New consumers",delta(peers,oldPeers),"good"),show("Former consumers",delta(oldPeers,peers),"bad"),
      probe.length?el("p.bad",{},probe.length+" reviewer checks failed in this provider"):"",
      el("details",{},el("summary",{},"Compare declarations and source"),
        el("p",{},"Base · "+(previous.join(", ")||"Unspecified")),
        el("p",{},"Head · "+(next.join(", ")||"Unspecified")),
        el("p.soft.small",{},current.source||"Inferred from folder membership"),
        el("pre",{style:"overflow:auto;max-height:240px"},v.patches[file]))));
  }
  return cards.length?el("div",{},el("h2.sect",{},"Who depends on the change"),
    el("p.soft.small",{},"◆ Edited in this PR · Arrows show declared relationships. Select a component to inspect its rules."),
    cards):"";
}

function requirements(view, component) {
  const records=(view?.requirements||[]).filter(r=>!component||component===r.component);
  if (!records.length) return "";
  const tests=view.evidence.head.cases;
  const groups=new Map();
  const status=r=>{
    const results=r.matches.map(([i])=>tests[i].status);
    if (!results.length) return "No result";
    if (results.includes("failed")) return "Failed";
    return results.every(x=>x==="passed")?"Passed":"Incomplete";
  };
  const row=r=>el("details.caseRow",{},el("summary",{},
    el(status(r)==="Passed"?"b.good":status(r)==="Failed"?"b.bad":"b.warn",{},status(r)),
    " · "+r.key+" · "+r.text+" ("+r.matches.length+")"),
    el("p.soft.small",{},r.kind+" · "+r.source),
    r.matches.map(([i,groups])=>el("details",{},el("summary",{},tests[i].status+" · "+caseTitle(tests[i].id)),
      el("p",{},groups.join(", ")),el("div.code",{},tests[i].id),
      tests[i].hits.map(([file,lines])=>el("div.soft.small",{},file+" · "+lines)))));
  for (const r of records){
    if (!groups.has(r.component)) groups.set(r.component,[]);
    groups.get(r.component).push(r);
  }
  const count=(items,key)=>items.filter(r=>status(r)===key).length;
  const list=el("div");
  const filter=el("select",{"aria-label":"Requirement status"},["All","No result","Failed","Incomplete","Passed"].map(x=>el("option",{},x)));
  function refresh(){
    list.replaceChildren();
    for(const [id,items] of groups){
      const selected=items.filter(r=>filter.value==="All"||status(r)===filter.value);
      if(!selected.length) continue;
      list.append(el("details.caseGroup",{open:!!component||filter.value!=="All"},el("summary",{},
        el("b",{},D.stations[id]?.name||id)," · "+count(items,"Passed")+"/"+items.length+" passed · "+count(items,"No result")+" missing"),
        selected.map(row)));
    }
  }
  filter.addEventListener("change",refresh);
  refresh();
  return el("section.card.room",{},el("h2",{},"Specification checks"),
    el("p",{},records.length+" requirements · "+count(records,"Passed")+" passed · "+count(records,"Failed")+" failed · "+count(records,"Incomplete")+" incomplete · "+count(records,"No result")+" without results"),
    el("p.soft.small",{},"Head suite only. A linked pass shows the case passed. Inspect its assertions for each condition in the rule."),
    filter,list);
}

let reviewSection = "Overview";

function reviewPage() {
  const v=D.review, e=v.evidence;
  if (!e) return reviewDetails();
  const checks=e.probe?.cases||[];
  const failures=checks.filter(t=>t.status==="failed");
  const passed=e.head.cases.filter(t=>t.status==="passed").length;
  const rules=v.requirements||[];
  const missing=rules.filter(r=>!r.matches.length);
  const body=el("div.dashBody");
  const tabs=el("div.dashTabs",{"aria-label":"Review sections"});
  const openSection=name=>{
    reviewSection=name;
    for(const b of tabs.children) b.setAttribute("aria-pressed",String(b.textContent===name));
    body.replaceChildren(...[views[name]()].flat(9).filter(Boolean));
  };
  const tile=(title,value,hint,target,tone)=>el("button.dashTile",{on:()=>openSection(target)},
    el("span.soft.small",{},title+" ↗"),el("strong."+tone,{},value),el("span.small",{},hint));

  const overview=()=>[
    el("div.dashStats",{},
      tile("Scope",v.files.length+" files","+"+v.files.reduce((a,f)=>a+f.more,0)+"  −"+v.files.reduce((a,f)=>a+f.less,0)+" lines","Changes",""),
      tile("Head tests",passed+" / "+e.head.cases.length,e.head.complete?"passed · "+e.base.cases.length+" base cases":"Partial results","Tests",e.head.complete&&passed===e.head.cases.length?"good":"warn"),
      tile("Reviewer checks",checks.length?failures.length+" failed":"No run",checks.length+" reported","Tests",failures.length?"bad":"soft"),
      tile("Spec gaps",missing.length+" no result",rules.length+" requirements","Specs","")),
    (!e.head.complete||!e.base.complete||(e.probe&&!e.probe.complete))?el("p.warn",{},"Partial run · some results are missing"):"",
    failures.length?el("div.alertx",{},el("b",{},"Failed reviewer checks"),failures.map(t=>el("div",{},caseTitle(t.id))),
      el("button.more",{on:()=>openSection("Tests")},"Inspect results →")):"",
    el("div.card.room",{},el("h2",{},"Affected areas"),
      v.parts.map(p=>el("button.dashLine",{on:()=>{openSection("Changes");body.querySelectorAll(".branchx")[v.parts.indexOf(p)]?.click();}},
        icon(D.stations[p.id]?.area||"part"),el("b",{},D.stations[p.id]?.name||p.id),
        el("span.soft.small",{},p.code+" code · "+p.tests+" test · "+p.words+" other lines"),"›")),
      el("p.soft.small",{},v.ways.length+" routes compared · "+v.look.length+" findings"),
      el("button.more",{on:()=>goHealth()},"Explore project health →")),
    el("details.card.room",{},el("summary",{},"Repository map · "+Object.keys(D.stations).length+" components"),repositoryOverview())
  ];
  const views={
    Overview:overview,
    Map:()=>repositoryOverview(),
    Changes:()=>changeMap(v),
    Contracts:()=>boundaryDiagram(v)||el("p",{},"No declared boundary found in changed files."),
    Tests:()=>testDelta(e),
    Specs:()=>requirements(v)||el("p",{},"No requirements recorded."),
    Findings:()=>reviewDetails()
  };
  for(const name of Object.keys(views)) tabs.append(el("button",{on:()=>openSection(name)},name));
  openSection(reviewSection);
  return [el("div.dashTop",{},el("div",{},el("h1",{},v.change?.title||"Review · "+D.name),
    el("div.soft.small",{},v.base+" → "+v.head+" · "+v.when)),
    D.interactiveReview?el("button.main",{disabled:!!busy,on:()=>ask({review:true})},busy||"Run all review tests"):
      el("details",{},el("summary",{},"Rerun locally"),el("code",{},"python -m tellback review "+v.base+" --interactive"),
        el("p",{},"Include the trusted reviewer file with --extra-tests."))),
    tabs,body];
}
