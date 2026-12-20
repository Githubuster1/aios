/* AIOS5 desktop shell + apps. Vanilla JS, offline. */
const $=(s,r=document)=>r.querySelector(s), ce=(t,c)=>{const e=document.createElement(t);if(c)e.className=c;return e;};
const API=(p,b)=>fetch(p,b?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)}:undefined);
const J=(p,b)=>API(p,b).then(r=>r.json());
const LS={get:(k,d)=>{try{return JSON.parse(localStorage.getItem("aios5."+k))??d}catch(e){return d}},
          set:(k,v)=>localStorage.setItem("aios5."+k,JSON.stringify(v))};

const I={ // inline SVG icons (stroke=currentColor)
 chat:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
 game:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="2" y="7" width="20" height="11" rx="4"/><path d="M7 11v3M5.5 12.5h3M15 12h.01M18 14h.01"/></svg>',
 kit:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2l8 4v6c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6z"/><path d="M12 8v6M9 11h6"/></svg>',
 yt:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="2" y="5" width="20" height="14" rx="4"/><path d="M10 9l5 3-5 3z" fill="currentColor"/></svg>',
 files:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
 web:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></svg>',
 term:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>',
 cog:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4 12H1M23 12h-3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/></svg>',
 power:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3v9M6.5 7a8 8 0 1 0 11 0"/></svg>',
 sun:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/></svg>',
 signal:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2a10 10 0 0 0-7 17M12 2a10 10 0 0 1 7 17M12 8v8"/></svg>'};

/* ---------------- window manager ---------------- */
const desk=$("#desktop"); let Z=20; const WINS={};
function focusWin(w){ w.style.zIndex=++Z; }
function openWin(id,opt){
  if(WINS[id]){ const w=WINS[id]; w.classList.remove("min"); focusWin(w); setActive(opt.title); return w; }
  const w=ce("div","win"); w.style.width=(opt.w||520)+"px"; w.style.height=(opt.h||440)+"px";
  const vw=innerWidth,vh=innerHeight;
  w.style.left=Math.max(10,(vw-(opt.w||520))/2+(Object.keys(WINS).length*24)%120-60)+"px";
  w.style.top=Math.max(46,(vh-(opt.h||440))/2-20)+"px";
  w.innerHTML=`<div class="titlebar"><div class="tl-dots"><i class="c"></i><i class="m"></i><i class="g"></i></div>
    <span class="ico">${opt.icon||""}</span><span class="ttl">${opt.title}</span></div>
    <div class="winbody"></div>`;
  desk.appendChild(w); WINS[id]=w; focusWin(w);
  const body=$(".winbody",w);
  $(".tl-dots .c",w).onclick=()=>{ w.remove(); delete WINS[id]; dockSync(); setActive(""); };
  $(".tl-dots .m",w).onclick=()=>{ w.classList.add("min"); dockSync(); };
  w.addEventListener("mousedown",()=>focusWin(w));
  dragify(w,$(".titlebar",w));
  opt.render(body,w); setActive(opt.title); dockSync();
  return w;
}
function setActive(t){ $("#activeTitle").textContent=t||""; }
function dragify(w,handle){
  let sx,sy,ox,oy,drag=false;
  handle.addEventListener("mousedown",e=>{ if(e.target.closest(".tl-dots"))return;
    drag=true;sx=e.clientX;sy=e.clientY;ox=parseInt(w.style.left);oy=parseInt(w.style.top);
    document.onmousemove=m=>{ if(!drag)return;
      w.style.left=Math.max(0,Math.min(innerWidth-80,ox+m.clientX-sx))+"px";
      w.style.top=Math.max(38,Math.min(innerHeight-40,oy+m.clientY-sy))+"px"; };
    document.onmouseup=()=>{drag=false;document.onmousemove=null;}; });
}

/* ---------------- dock ---------------- */
const APPS=[
 {id:"chat",name:"AI",icon:I.chat,open:openChat},
 {id:"games",name:"Games",icon:I.game,open:openGames},
 {id:"kit",name:"Survival",icon:I.kit,open:openSurvival},
 {id:"yt",name:"Videos",icon:I.yt,open:openYouTube},
 {id:"files",name:"Files",icon:I.files,open:openFiles},
 {id:"web",name:"Browser",icon:I.web,open:()=>launch("browser","Browser")},
 {id:"term",name:"Terminal",icon:I.term,open:()=>launch("terminal","Terminal")},
 {id:"settings",name:"Settings",icon:I.cog,open:openSettings},
 {id:"power",name:"Power",icon:I.power,open:openPower,cls:"power"},
];
function buildDock(){ const d=$("#dock");
  APPS.forEach(a=>{ const b=ce("div","dicon"+(a.cls?" "+a.cls:"")); b.dataset.id=a.id;
    b.innerHTML=a.icon+`<span>${a.name}</span>`; b.onclick=a.open; d.appendChild(b); }); }
function dockSync(){ document.querySelectorAll(".dicon").forEach(b=>
  b.classList.toggle("run",!!WINS[b.dataset.id]&&!WINS[b.dataset.id].classList.contains("min"))); }
function launch(app,label){ J("/api/launch",{app}).then(r=>toast(r.ok?`Opening ${label}…`:`${label}: ${r.msg}`)); }

/* ---------------- toast ---------------- */
let toastT; function toast(msg){ let t=$("#toast"); if(!t){t=ce("div");t.id="toast";
  Object.assign(t.style,{position:"fixed",bottom:"86px",left:"50%",transform:"translateX(-50%)",
   zIndex:300,background:"rgba(17,25,37,.92)",border:"1px solid var(--line)",borderRadius:"12px",
   padding:"10px 16px",fontSize:"13px",backdropFilter:"blur(12px)",boxShadow:"0 10px 30px rgba(0,0,0,.5)"});
  document.body.appendChild(t);} t.textContent=msg; t.style.opacity=1;
  clearTimeout(toastT); toastT=setTimeout(()=>t.style.opacity=0,2600); }

/* ---------------- top bar ---------------- */
function clock(){ const d=new Date();
  $("#s-clock").textContent=d.toLocaleDateString([], {weekday:"short",day:"2-digit",month:"short"})+"  "+
    d.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"}); }
let SYS={};
async function sysPoll(){ try{ SYS=await J("/api/sys");
  const n=$("#s-net"); n.textContent=SYS.online?"● online":"● offline"; n.className=SYS.online?"on":"off";
  $("#s-bat").textContent=SYS.battery?((SYS.battery.status==="Charging"?"⚡ ":"▮ ")+SYS.battery.pct+"%"):"▮ AC";
  $("#s-model").textContent="⬢ "+(SYS.model||"no model");
  $("#s-gps").innerHTML=SYS.gps?`<span class="amber">📍 ${SYS.gps.lat.toFixed(2)},${SYS.gps.lon.toFixed(2)}</span>`:"";
 }catch(e){} }
function latlon(){ if(SYS.gps) return [SYS.gps.lat,SYS.gps.lon];
  const m=LS.get("manualLoc",null); return m?[m.lat,m.lon]:null; }

/* ================= APPS ================= */
/* ---- AI chat ---- */
function openChat(){ openWin("chat",{title:"AIOS AI",icon:I.chat,w:560,h:520,render:(b)=>{
  b.innerHTML=`<div class="chat-log" id="clog"></div>`;
  b.style.display="flex";b.style.flexDirection="column";
  const bar=ce("div","row"); bar.style.marginTop="10px";
  bar.innerHTML=`<input class="fld" id="cin" placeholder="Ask your offline model…" style="flex:1">
    <button class="btn primary" id="csend">Send</button>`;
  b.appendChild(bar);
  const log=$("#clog",b); const sys=LS.get("aiSystem","");
  const msgs=[]; addMsg(log,"sys",sys?`Mode: ${LS.get("aiMode","")}`:"AIOS AI — talking to your local model. Fully offline.");
  const send=async()=>{ const inp=$("#cin",b); const text=inp.value.trim(); if(!text)return; inp.value="";
    addMsg(log,"you",text); msgs.push({role:"user",content:text});
    const ai=addMsg(log,"ai","");
    try{ const r=await API("/api/chat",{messages:msgs,system:sys});
      const rd=r.body.getReader(),dec=new TextDecoder(); let buf="",acc="";
      while(true){ const {value,done}=await rd.read(); if(done)break; buf+=dec.decode(value,{stream:true});
        let nl; while((nl=buf.indexOf("\n"))>=0){ const line=buf.slice(0,nl);buf=buf.slice(nl+1);
          if(!line.trim())continue; let j;try{j=JSON.parse(line)}catch(e){continue;}
          if(j.error){ai.textContent="("+j.error+")";ai.className="msg sys";return;}
          if(j.t){acc+=j.t;ai.textContent=acc;log.scrollTop=log.scrollHeight;} } }
      msgs.push({role:"assistant",content:acc});
    }catch(e){ ai.textContent="(connection error)";ai.className="msg sys"; } };
  $("#csend",b).onclick=send; $("#cin",b).addEventListener("keydown",e=>{if(e.key==="Enter")send();});
  setTimeout(()=>$("#cin",b).focus(),50);
}});}
function addMsg(log,cls,txt){ const m=ce("div","msg "+cls); m.textContent=txt; log.appendChild(m); log.scrollTop=log.scrollHeight; return m; }

/* ---- Games ---- */
function openGames(){ openWin("games",{title:"Arcade",icon:I.game,w:560,h:560,render:(b)=>{
  b.innerHTML=`<h2 class="app-h">Arcade</h2><div class="sub">Offline. Keyboard + mouse.</div>
   <div class="grid" id="ggrid"></div><div id="gstage"></div>`;
  const g=$("#ggrid",b); [["Snake",snakeGame],["2048",g2048],["Tic-Tac-Toe",tttGame]].forEach(([nm,fn])=>{
    const t=ce("div","tile"); t.innerHTML=`<div class="ti">${I.game}</div><h3>${nm}</h3>`;
    t.onclick=()=>{ $("#ggrid",b).style.display="none"; fn($("#gstage",b),()=>{ $("#gstage",b).innerHTML="";$("#ggrid",b).style.display="grid"; }); }; g.appendChild(t); });
}});}
function gameBack(stage,back){ const bk=ce("button","btn ghost");bk.textContent="‹ Back";bk.style.marginBottom="10px";bk.onclick=back;stage.appendChild(bk); }
function snakeGame(stage,back){ stage.innerHTML="";gameBack(stage,back);
  const W=26,H=18,C=18; const cv=ce("canvas");cv.width=W*C;cv.height=H*C;cv.style.borderRadius="12px";cv.style.background="rgba(0,0,0,.35)";cv.tabIndex=0;stage.appendChild(cv);
  const st=ce("div");st.className="sub";st.style.marginTop="8px";st.textContent="Arrows / WASD";stage.appendChild(st);
  const x=cv.getContext("2d"); let body=[[13,9]],dx=1,dy=0,food=[5,5],score=0,dead=false,sp=130;
  const key=e=>{const k=e.key;if((k==="ArrowUp"||k==="w")&&dy==0){dx=0;dy=-1}else if((k==="ArrowDown"||k==="s")&&dy==0){dx=0;dy=1}
    else if((k==="ArrowLeft"||k==="a")&&dx==0){dx=-1;dy=0}else if((k==="ArrowRight"||k==="d")&&dx==0){dx=1;dy=0}};
  cv.addEventListener("keydown",key);setTimeout(()=>cv.focus(),30);
  const T=setInterval(()=>{ if(dead){clearInterval(T);return;}
    let h=[body[body.length-1][0]+dx,body[body.length-1][1]+dy];
    if(h[0]<0||h[0]>=W||h[1]<0||h[1]>=H||body.some(s=>s[0]==h[0]&&s[1]==h[1])){dead=true;
      x.fillStyle="#ff6f6f";x.font="bold 22px sans-serif";x.textAlign="center";x.fillText("Game over — "+score,cv.width/2,cv.height/2);clearInterval(T);return;}
    body.push(h); if(h[0]==food[0]&&h[1]==food[1]){score++;do{food=[rnd(W),rnd(H)]}while(body.some(s=>s[0]==food[0]&&s[1]==food[1]));}else body.shift();
    x.clearRect(0,0,cv.width,cv.height); x.fillStyle="#ff6f6f";x.beginPath();x.arc(food[0]*C+C/2,food[1]*C+C/2,C/2-2,0,7);x.fill();
    body.forEach((s,i)=>{x.fillStyle=i==body.length-1?"#58e08b":"#2f9e6a";x.fillRect(s[0]*C+1,s[1]*C+1,C-2,C-2);});
    st.textContent="Score "+score; },sp);
  stage._stop=()=>clearInterval(T);
}
function g2048(stage,back){ stage.innerHTML="";gameBack(stage,back);
  let g=[[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]],score=0;
  const wrap=ce("div");wrap.style.cssText="display:grid;grid-template-columns:repeat(4,64px);gap:8px;margin-top:6px";stage.appendChild(wrap);
  const st=ce("div");st.className="sub";st.style.marginTop="10px";stage.appendChild(st);
  const cells=[];for(let i=0;i<16;i++){const c=ce("div");c.style.cssText="height:64px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:22px;background:rgba(255,255,255,.05)";wrap.appendChild(c);cells.push(c);}
  const add=()=>{const e=[];g.forEach((r,y)=>r.forEach((v,x)=>{if(!v)e.push([y,x])}));if(e.length){const[y,x]=e[rnd(e.length)];g[y][x]=Math.random()<.1?4:2;}};
  const draw=()=>{for(let i=0;i<16;i++){const v=g[i>>2][i&3];cells[i].textContent=v||"";cells[i].style.background=!v?"rgba(255,255,255,.05)":v<64?"rgba(51,214,196,.25)":"linear-gradient(180deg,#33d6c4,#1fb3a3)";cells[i].style.color=v<64?"#e9eef7":"#042";}st.textContent="Score "+score;};
  const slide=row=>{let t=row.filter(v=>v),o=[];for(let i=0;i<t.length;i++){if(t[i]==t[i+1]){o.push(t[i]*2);score+=t[i]*2;i++;}else o.push(t[i]);}while(o.length<4)o.push(0);return o;};
  const move=k=>{const B=JSON.stringify(g);
    if(k=="ArrowLeft")g=g.map(r=>slide(r));
    else if(k=="ArrowRight")g=g.map(r=>slide(r.slice().reverse()).reverse());
    else if(k=="ArrowUp"){for(let c=0;c<4;c++){let col=slide([g[0][c],g[1][c],g[2][c],g[3][c]]);for(let r=0;r<4;r++)g[r][c]=col[r];}}
    else if(k=="ArrowDown"){for(let c=0;c<4;c++){let col=slide([g[3][c],g[2][c],g[1][c],g[0][c]]);for(let r=0;r<4;r++)g[3-r][c]=col[r];}}else return;
    if(JSON.stringify(g)!=B)add(); draw();};
  const kh=e=>{if(e.key.startsWith("Arrow")){e.preventDefault();move(e.key);}};
  document.addEventListener("keydown",kh); stage._stop=()=>document.removeEventListener("keydown",kh);
  add();add();draw();
}
function tttGame(stage,back){ stage.innerHTML="";gameBack(stage,back);
  let b=Array(9).fill(""); const wrap=ce("div");wrap.style.cssText="display:grid;grid-template-columns:repeat(3,70px);gap:8px;margin-top:6px";stage.appendChild(wrap);
  const st=ce("div");st.className="sub";st.style.marginTop="10px";st.textContent="You are X";stage.appendChild(st);
  const L=[[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
  const win=p=>L.some(t=>t.every(i=>b[i]==p));
  const ai=()=>{for(const p of["O","X"])for(let i=0;i<9;i++)if(!b[i]){b[i]=p;if(win(p)){b[i]="O";return;}b[i]="";}
    for(const i of[4,0,2,6,8,1,3,5,7])if(!b[i]){b[i]="O";return;}};
  const cells=[];for(let i=0;i<9;i++){const c=ce("div");c.style.cssText="height:70px;border-radius:12px;background:rgba(255,255,255,.05);display:flex;align-items:center;justify-content:center;font-size:30px;font-weight:700;cursor:pointer";
    c.onclick=()=>{if(b[i]||win("X")||win("O"))return;b[i]="X";draw();if(win("X")){st.textContent="You win!";return;}if(!b.includes("")){st.textContent="Draw";return;}ai();draw();if(win("O"))st.textContent="AIOS wins";else if(!b.includes(""))st.textContent="Draw";};
    wrap.appendChild(c);cells.push(c);}
  const draw=()=>cells.forEach((c,i)=>{c.textContent=b[i];c.style.color=b[i]=="X"?"#33d6c4":"#ff6f6f";});
}
const rnd=n=>Math.floor(Math.random()*n);

/* ---- Survival ---- */
const SV={
 sunTimes(lat,lon,date,tz){const r=Math.PI/180,d=Math.floor((Date.UTC(date.getFullYear(),date.getMonth(),date.getDate())-Date.UTC(2000,0,1))/864e5)+.0008;
   const Js=d-lon/360,M=(357.5291+.98560028*Js)%360,C=1.9148*Math.sin(M*r)+.02*Math.sin(2*M*r)+.0003*Math.sin(3*M*r);
   const lam=(M+C+180+102.9372)%360,Jt=2451545+Js+.0053*Math.sin(M*r)-.0069*Math.sin(2*lam*r);
   const dec=Math.asin(Math.sin(lam*r)*Math.sin(23.44*r));
   const cosH=(Math.sin(-.83*r)-Math.sin(lat*r)*Math.sin(dec))/(Math.cos(lat*r)*Math.cos(dec));
   const loc=j=>{const dt=new Date((j-2440587.5)*864e5);return dt;};
   if(cosH>=1)return{polar:"night"};if(cosH<=-1)return{polar:"day"};
   const H=Math.acos(cosH)/r,Jr=Jt-H/360,Js2=Jt+H/360;
   const fmt=dt=>{const h=(dt.getUTCHours()+tz+24)%24;return String(Math.floor(h)).padStart(2,"0")+":"+String(dt.getUTCMinutes()).padStart(2,"0");};
   return{sunrise:fmt(loc(Jr)),noon:fmt(loc(Jt)),sunset:fmt(loc(Js2)),sunsetDt:loc(Js2),daylight:Math.round((Js2-Jr)*1440)};},
 moon(date){const ref=Date.UTC(2000,0,6,18,14),syn=29.530588853,age=(((date-ref)/864e5)%syn+syn)%syn;
   const ill=(1-Math.cos(2*Math.PI*age/syn))/2,names=["New Moon","Waxing Crescent","First Quarter","Waxing Gibbous","Full Moon","Waning Gibbous","Last Quarter","Waning Crescent"];
   return[names[Math.round(age/syn*8)%8],ill];},
 windChill(t,w){if(t>10||w<5)return t;const v=Math.pow(w,.16);return Math.round((13.12+.6215*t-11.37*v+.3965*t*v)*10)/10;},
 heatIndex(t,h){const T=t*9/5+32;if(T<80)return Math.round((T-32)*5/9*10)/10;const hi=-42.379+2.04901523*T+10.14333127*h-.22475541*T*h-6.83783e-3*T*T-5.481717e-2*h*h+1.22874e-3*T*T*h+8.5282e-4*T*h*h-1.99e-6*T*T*h*h;return Math.round((hi-32)*5/9*10)/10;},
 haversine(a,b){const R=6371,r=Math.PI/180,dLa=(b[0]-a[0])*r,dLo=(b[1]-a[1])*r,q=Math.sin(dLa/2)**2+Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(q));},
 bearing(a,b){const r=Math.PI/180,y=Math.sin((b[1]-a[1])*r)*Math.cos(b[0]*r),x=Math.cos(a[0]*r)*Math.sin(b[0]*r)-Math.sin(a[0]*r)*Math.cos(b[0]*r)*Math.cos((b[1]-a[1])*r);return(Math.atan2(y,x)/r+360)%360;},
 compass(d){return["N","NE","E","SE","S","SW","W","NW"][Math.round(d/45)%8];},
 MORSE:{A:".-",B:"-...",C:"-.-.",D:"-..",E:".",F:"..-.",G:"--.",H:"....",I:"..",J:".---",K:"-.-",L:".-..",M:"--",N:"-.",O:"---",P:".--.",Q:"--.-",R:".-.",S:"...",T:"-",U:"..-",V:"...-",W:".--",X:"-..-",Y:"-.--",Z:"--..","0":"-----","1":".----","2":"..---","3":"...--","4":"....-","5":".....","6":"-....","7":"--...","8":"---..","9":"----."," ":"/"},
 morse(s){return[...s.toUpperCase()].map(c=>SV.MORSE[c]||"").join(" ").trim();}
};
function openSurvival(){ openWin("kit",{title:"Survival kit",icon:I.kit,w:560,h:520,render:(b)=>{
  const tabs=["Sun & Moon","Field math","GPS","Medical","Checklist","Signal"];
  b.innerHTML=`<div class="tabs" id="svtabs"></div><div id="svbody"></div>`;
  const tb=$("#svtabs",b),bd=$("#svbody",b); const rend=[svSun,svMath,svGps,svMedical,svChecklist,svSignal];
  tabs.forEach((t,i)=>{const e=ce("div","tab"+(i==0?" on":""));e.textContent=t;e.onclick=()=>{tb.querySelectorAll(".tab").forEach(x=>x.classList.remove("on"));e.classList.add("on");rend[i](bd);};tb.appendChild(e);});
  svSun(bd);
}});}
function svSun(b){ const ll=latlon(); const now=new Date(); const [mn,ill]=SV.moon(now);
  let h=`<div class="read">`;
  if(ll){const tz=-new Date().getTimezoneOffset()/60;const t=SV.sunTimes(ll[0],ll[1],now,tz);
    if(t.polar=="night")h+=`Polar night — sun doesn't rise today.<br>`;
    else if(t.polar=="day")h+=`Midnight sun — sun doesn't set today.<br>`;
    else{h+=`<span class="k">Sunrise</span><span class="v">${t.sunrise}</span><br>
      <span class="k">Solar noon</span><span class="v">${t.noon}</span><br>
      <span class="k">Sunset</span><span class="v">${t.sunset}</span><br>
      <span class="k">Daylight</span><span class="v">${t.daylight/60|0}h ${t.daylight%60}m</span><br>`;
      const mins=Math.round((t.sunsetDt-now)/60000);
      if(mins>0)h+=`<span class="k">Until dark</span><span class="v">${mins/60|0}h ${mins%60}m</span><br>`;
      else h+=`<span class="k">Until dark</span><span class="v">after sunset</span><br>`;
    }
    h+=`<span class="k">Location</span><span class="v">${ll[0].toFixed(3)}, ${ll[1].toFixed(3)}</span><br>`;
  } else h+=`No location yet — set one in the GPS tab.<br>`;
  h+=`<span class="k">Moon</span><span class="v">${mn} (${Math.round(ill*100)}% lit)</span></div>`;
  b.innerHTML=h;
}
function svMath(b){ b.innerHTML=`<div class="read" id="mres" style="color:var(--green);min-height:28px">—</div>`;
  const R=$("#mres",b); const mk=(label,fields,fn)=>{const r=ce("div","row");r.style.margin="8px 0";
    r.innerHTML=`<span style="width:120px;font-size:13px">${label}</span>`+fields.map(f=>`<input class="fld" style="width:76px" placeholder="${f}">`).join("");
    const btn=ce("button","btn primary");btn.textContent="=";btn.onclick=()=>{const v=[...r.querySelectorAll("input")].map(i=>parseFloat(i.value));R.textContent=fn(v);};r.appendChild(btn);b.appendChild(r);};
  mk("Wind chill",["°C","km/h"],v=>`Wind chill: ${SV.windChill(v[0],v[1])} °C`);
  mk("Heat index",["°C","hum%"],v=>`Heat index: ${SV.heatIndex(v[0],v[1])} °C`);
  mk("Rationing",["have","/day"],v=>`Lasts ${(v[0]/v[1]).toFixed(1)} days`);
  mk("Dead reckon",["head°","km/h","hrs"],v=>{const d=v[1]*v[2];return `Travelled ${d.toFixed(1)} km on ${v[0]}°`;});
  const tip=ce("div","sub");tip.style.marginTop="10px";tip.textContent="Rules of thumb: ~3 L water/day, ~2000 kcal/day.";b.appendChild(tip);
}
function svGps(b){ const ll=latlon(); const wps=LS.get("waypoints",{});
  let h=`<div class="read">${ll?`<span class="k">Position</span><span class="v">${ll[0].toFixed(5)}, ${ll[1].toFixed(5)}</span>`:"No fix — plug in a USB GPS or set a location."}</div>`;
  h+=`<div class="row" style="margin:12px 0"><input class="fld" id="gset" style="flex:1" placeholder="set location  lat,lon"><button class="btn" id="gsetb">Set</button></div>`;
  h+=`<div class="row" style="margin-bottom:10px"><input class="fld" id="gwp" style="flex:1" placeholder="save current as…"><button class="btn" id="gwpb">Save</button></div>`;
  h+=`<div id="wplist"></div>`; b.innerHTML=h;
  const drawW=()=>{const w=LS.get("waypoints",{});const el=$("#wplist",b);el.innerHTML=Object.keys(w).length?`<div class="sub">Waypoints</div>`:"";
    for(const n in w){const d=ce("div");d.className="read";d.style.fontSize="13px";let line=`<span class="k">${n}</span><span class="v">${w[n][0].toFixed(3)},${w[n][1].toFixed(3)}</span>`;
      if(ll){const dist=SV.haversine(ll,w[n]),br=SV.bearing(ll,w[n]);line+=` <span class="chip">${dist<1?Math.round(dist*1000)+" m":dist.toFixed(1)+" km"} ${SV.compass(br)} ${Math.round(br)}°</span>`;}d.innerHTML=line;el.appendChild(d);}};
  $("#gsetb",b).onclick=()=>{const m=$("#gset",b).value.split(",").map(x=>parseFloat(x));if(m.length==2&&!isNaN(m[0])){LS.set("manualLoc",{lat:m[0],lon:m[1]});toast("Location set");svGps(b);}};
  $("#gwpb",b).onclick=()=>{const n=$("#gwp",b).value.trim();const cur=latlon();if(n&&cur){const w=LS.get("waypoints",{});w[n]=[cur[0],cur[1]];LS.set("waypoints",w);svGps(b);}};
  drawW();
}
function svMedical(b){ const d=LS.get("medical",{}); const F=["Name","Blood type","Allergies","Medications","Conditions","Emergency contact"];
  b.innerHTML=`<div class="sub">Shown big on the rescue beacon. Stored only on this machine.</div>`;
  F.forEach(k=>{const r=ce("div","row");r.style.margin="7px 0";r.innerHTML=`<span style="width:130px;font-size:12.5px;color:var(--cyan)">${k}</span>`;
    const inp=ce("input","fld");inp.style.flex="1";inp.value=d[k]||"";inp.oninput=()=>{d[k]=inp.value;LS.set("medical",d);};r.appendChild(inp);b.appendChild(r);});
}
function svChecklist(b){ let d=LS.get("checklist",["Water (3L/person/day)","Food / rations","First-aid kit","Flashlight + batteries","Power bank charged","Warm layers","Lighter / matches","Documents + cash"].map(t=>[t,false]));
  const box=ce("div");b.innerHTML="";b.appendChild(box);
  const draw=()=>{box.innerHTML="";d.forEach((it,i)=>{const r=ce("label","fileitem");r.style.cursor="pointer";
    r.innerHTML=`<input type="checkbox" ${it[1]?"checked":""}> <span style="${it[1]?'text-decoration:line-through;color:var(--faint)':''}">${it[0]}</span>`;
    r.querySelector("input").onchange=e=>{d[i][1]=e.target.checked;LS.set("checklist",d);draw();};box.appendChild(r);});};
  const add=ce("div","row");add.style.marginTop="10px";add.innerHTML=`<input class="fld" style="flex:1" placeholder="add item"><button class="btn">Add</button>`;
  add.querySelector("button").onclick=()=>{const v=add.querySelector("input").value.trim();if(v){d.push([v,false]);LS.set("checklist",d);draw();add.querySelector("input").value="";}};
  b.appendChild(add);draw();
}
function svSignal(b){ b.innerHTML=`<div class="sub">Turn the screen into a light to be seen in the dark.</div><div class="grid" id="sgrid"></div>`;
  const g=$("#sgrid",b); [["Torch",()=>lightScreen("torch")],["Strobe",()=>lightScreen("strobe")],["SOS flash",()=>lightScreen("sos")],["Morse sender",morseWin],["Rescue beacon",beaconWin]].forEach(([nm,fn])=>{
    const t=ce("div","tile");t.innerHTML=`<div class="ti">${I.signal}</div><h3>${nm}</h3>`;t.onclick=fn;g.appendChild(t);});
}
function lightScreen(mode){ const o=ce("div");Object.assign(o.style,{position:"fixed",inset:0,zIndex:500,background:"#fff",cursor:"pointer"});
  const hint=ce("div");hint.textContent="tap to stop";hint.style.cssText="color:#bbb;font-size:14px;position:absolute;top:50%;left:50%;transform:translate(-50%,-50%)";o.appendChild(hint);
  document.body.appendChild(o); let iv;
  const stop=()=>{clearInterval(iv);o.remove();}; o.onclick=stop;
  if(mode=="strobe"){let on=true;iv=setInterval(()=>{on=!on;o.style.background=on?"#fff":"#000";},90);}
  if(mode=="sos"){const seq=morseTimeline(SV.morse("SOS"),250);let i=0;const run=()=>{if(i>=seq.length)i=0;const[s,d]=seq[i++];o.style.background=s?"#fff":"#000";iv=setTimeout(run,d);};run();o.onclick=()=>{clearTimeout(iv);o.remove();};}
}
function morseTimeline(code,u){const s=[];for(const c of code){if(c==".")s.push([1,u],[0,u]);else if(c=="-")s.push([1,3*u],[0,u]);else if(c==" ")s.push([0,2*u]);else if(c=="/")s.push([0,6*u]);}return s;}
function morseWin(){ openWin("morse",{title:"Morse sender",icon:I.signal,w:480,h:300,render:(b)=>{
  b.innerHTML=`<input class="fld" id="min" value="SOS" placeholder="message"><div class="read" id="mout" style="margin:14px 0;color:var(--green);word-break:break-all"></div>
    <div class="row"><button class="btn" id="mshow">Show code</button><button class="btn amber" id="mflash">Flash screen</button></div>`;
  const show=()=>$("#mout",b).textContent=SV.morse($("#min",b).value);
  $("#mshow",b).onclick=show; $("#min",b).oninput=show; show();
  $("#mflash",b).onclick=()=>{const code=SV.morse($("#min",b).value);const seq=morseTimeline(code,200);
    const o=ce("div");Object.assign(o.style,{position:"fixed",inset:0,zIndex:500,background:"#000",cursor:"pointer"});document.body.appendChild(o);
    let i=0,iv;const run=()=>{if(i>=seq.length){o.remove();return;}const[s,d]=seq[i++];o.style.background=s?"#fff":"#000";iv=setTimeout(run,d);};o.onclick=()=>{clearTimeout(iv);o.remove();};run();};
}});}
function beaconWin(){ const ll=latlon(),med=LS.get("medical",{});
  const o=ce("div");Object.assign(o.style,{position:"fixed",inset:0,zIndex:500,background:"#001a00",cursor:"pointer",display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"center",gap:"18px",color:"#49ff8b",textAlign:"center"});
  o.innerHTML=`<div style="font-size:46px;font-weight:800">⚠ NEED HELP ⚠</div>
    <div style="font-size:40px;font-weight:800;color:#fff;font-family:var(--mono)">${ll?ll[0].toFixed(5)+", "+ll[1].toFixed(5):"location unknown"}</div>
    <div style="font-size:19px;color:#9fe9bf">${[med.Name&&"Name: "+med.Name,med["Blood type"]&&"Blood: "+med["Blood type"],med.Allergies&&"Allergies: "+med.Allergies].filter(Boolean).join("<br>")}</div>
    <div style="position:absolute;bottom:24px;color:#2f6f4a;font-size:13px">tap to close</div>`;
  o.onclick=()=>o.remove();document.body.appendChild(o);
}

/* ---- YouTube / offline videos ---- */
function openYouTube(){ openWin("yt",{title:"Videos (offline)",icon:I.yt,w:580,h:540,render:(b)=>{
  b.innerHTML=`<h2 class="app-h">Offline videos</h2><div class="sub">Download while online; watch anytime offline.</div>
   <div class="row"><input class="fld" id="yurl" style="flex:1" placeholder="paste a video URL…"><button class="btn primary" id="ydl">Download</button></div>
   <div class="sub" id="ystat" style="margin-top:8px"></div>
   <div id="vplayer" style="margin:12px 0"></div>
   <div class="grid" id="vlib" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr))"></div>`;
  const stat=$("#ystat",b);
  const refresh=async()=>{const r=await J("/api/videos");const lib=$("#vlib",b);lib.innerHTML="";
    if(!r.videos.length)lib.innerHTML=`<div class="sub">No saved videos yet.</div>`;
    r.videos.forEach(v=>{const c=ce("div","vid");c.innerHTML=`<div class="ti" style="color:var(--amber)">${I.yt}</div><div class="nm">${v.name}</div>`;
      c.onclick=()=>{$("#vplayer",b).innerHTML=`<video controls autoplay src="/video/${encodeURIComponent(v.name)}"></video>`;};lib.appendChild(c);});};
  let poll;
  $("#ydl",b).onclick=async()=>{const url=$("#yurl",b).value.trim();if(!url)return;
    const r=await J("/api/ytdl",{url});if(!r.ok){stat.textContent=r.msg;return;}
    stat.innerHTML=`<span class="spin"></span> downloading…`;
    poll=setInterval(async()=>{const s=await J("/api/ytdl/status");stat.innerHTML=s.status=="running"?`<span class="spin"></span> ${s.line}`:s.line;
      if(s.status=="done"){clearInterval(poll);$("#yurl",b).value="";refresh();}if(s.status=="error")clearInterval(poll);},1200);};
  refresh();
}});}

/* ---- Files ---- */
function openFiles(){ openWin("files",{title:"Files",icon:I.files,w:560,h:500,render:(b)=>{
  b.innerHTML=`<div class="row" style="margin-bottom:10px"><button class="btn" id="fup">↑ Up</button><span class="sub" id="fpath" style="margin:0"></span></div><div id="flist"></div>`;
  const load=async(p)=>{const r=await J("/api/fs?path="+encodeURIComponent(p||""));$("#fpath",b).textContent=r.path;
    const list=$("#flist",b);list.innerHTML="";$("#fup",b).onclick=()=>load(r.parent);
    r.dirs.forEach(d=>{const e=ce("div","fileitem dir");e.innerHTML=`<span class="fi">${I.files}</span>${d}`;e.onclick=()=>load(r.path+"/"+d);list.appendChild(e);});
    r.files.forEach(f=>{const e=ce("div","fileitem");e.innerHTML=`<span class="fi">▪</span>${f.name} <span class="sub" style="margin:0 0 0 auto">${fmtSize(f.size)}</span>`;
      e.onclick=()=>J("/api/open",{path:r.path+"/"+f.name}).then(x=>toast(x.ok?"Opening…":"Can't open"));list.appendChild(e);});};
  load("");
}});}
const fmtSize=n=>n>1e6?(n/1e6).toFixed(1)+" MB":n>1e3?(n/1e3|0)+" KB":n+" B";

/* ---- Settings ---- */
function openSettings(){ openWin("settings",{title:"Settings",icon:I.cog,w:480,h:400,render:(b)=>{
  b.innerHTML=`<h2 class="app-h">Settings</h2>
   <div class="read" style="font-size:13px">
     <span class="k">Model</span><span class="v">${SYS.model||"none — start Ollama"}</span><br>
     <span class="k">Network</span><span class="v">${SYS.online?"online":"offline"}</span><br>
     <span class="k">Battery</span><span class="v">${SYS.battery?SYS.battery.pct+"% "+SYS.battery.status:"AC"}</span><br>
     <span class="k">GPS</span><span class="v">${SYS.gps?SYS.gps.lat.toFixed(3)+","+SYS.gps.lon.toFixed(3):"no fix"}</span><br>
   </div>
   <div class="sub" style="margin-top:14px">AI expert modes — prime the model for a situation:</div>
   <div class="row" id="modes"></div>
   <div class="sub" style="margin-top:16px">AIOS5 · offline AI OS</div>`;
  const modes={Normal:"",Medic:"You are a calm wilderness first-aid expert. Give clear, step-by-step first-aid guidance. Add a reminder to seek professional help when possible.",Fixit:"You are a practical repair expert. Help fix tools, electronics, vehicles and gear with what's on hand.",Forage:"You are a cautious wild-food and survival expert. Help identify edible plants and find water, always warning about look-alikes and risks."};
  const cur=LS.get("aiMode","Normal");
  Object.keys(modes).forEach(m=>{const btn=ce("button","btn"+(m==cur?" primary":""));btn.textContent=m;
    btn.onclick=()=>{LS.set("aiMode",m);LS.set("aiSystem",modes[m]);toast("AI mode: "+m);openSettings();if(WINS.chat){WINS.chat.remove();delete WINS.chat;}};$("#modes",b).appendChild(btn);});
}});}

/* ---- Power ---- */
function openPower(){ openWin("power",{title:"Power",icon:I.power,w:360,h:260,render:(b)=>{
  b.innerHTML=`<h2 class="app-h">Power</h2><div class="sub">AIOS5 session</div><div style="display:flex;flex-direction:column;gap:10px;margin-top:10px">
   <button class="btn amber" id="preboot">Restart</button>
   <button class="btn" id="poff" style="background:rgba(255,111,111,.15);border-color:rgba(255,111,111,.4)">Shut down</button>
   <button class="btn ghost" id="pexit">Exit to desktop / terminal</button></div>`;
  $("#preboot",b).onclick=()=>confirmDo("Restart the machine?",()=>J("/api/power",{action:"reboot"}));
  $("#poff",b).onclick=()=>confirmDo("Shut down the machine?",()=>J("/api/power",{action:"poweroff"}));
  $("#pexit",b).onclick=()=>toast("Press Ctrl+Alt+F-key or close the kiosk to reach a terminal.");
}});}
function confirmDo(msg,fn){ if(confirm(msg))fn(); }

/* ---------------- boot ---------------- */
function boot(){ buildDock(); clock(); sysPoll(); setInterval(clock,1000); setInterval(sysPoll,4000);
  const qp=new URLSearchParams(location.search);
  setTimeout(()=>{ $("#boot").classList.add("hidden"); setTimeout(()=>$("#boot").remove(),700);
    const o=qp.get("open"); if(o){ const a=APPS.find(x=>x.id==o); if(a)a.open(); } else openChat(); },1500); }
boot();
