import { panel } from "./planner-ui.js";
export function difference(a,b) {
  if(!a?.length || a.length!==b?.length) return null;
  let sum=0;
  for(let i=0;i<a.length;i+=4) for(let j=0;j<3;j++) sum+=Math.abs(a[i+j]-b[i+j]);
  return sum*400/(a.length*3*255);
}

export function printAdvice(prints,spools) {
  const uses=new Map(), failures=new Map();
  for(const p of prints.slice(0,100)) {
    if(p.outcome==="failed" && p.reason) failures.set(p.reason,(failures.get(p.reason)||0)+1);
    const sums=new Map();
    for(const u of p.use||[]) if(u.grams>0) sums.set(u.spool,(sums.get(u.spool)||0)+u.grams);
    for(const [id,n] of sums) uses.set(id,[...(uses.get(id)||[]),n]);
  }
  const low=[];
  for(const s of spools) {
    const samples=uses.get(s.id);
    if(!samples || samples.length<3 || !Number.isFinite(s.left)) continue;
    const mean=samples.reduce((a,b)=>a+b)/samples.length;
    if(s.left<2*mean) low.push({s,mean,count:samples.length});
  }
  return {low:low.sort((a,b)=>a.s.left/a.mean-b.s.left/b.mean)[0],reason:[...failures].sort((a,b)=>b[1]-a[1])[0]};
}

export function openPlanner(app) {
  const h=app._hass;
  const {section,t,node,input,select,live,notes,button,dialog,advice}=panel(h,app.lang?"Print check":"Printtjek",!app.lang);
  const {spools,printers}=app.data;
  const {low,reason}=printAdvice(app.data.prints||[],spools);
  advice("print",[
    low && ["stock",low.s.name+" · "+low.s.left.toFixed(1)+" g",t("Under to typiske print tilbage. Gns. ","Less than two typical prints left. Mean ")+low.mean.toFixed(1)+" g / "+low.count+t(" registrerede print"," recorded prints")],
    reason && ["failure",app.t("r_"+reason[0]),t("Hyppigste registrerede fejl i viste print · ","Most frequent recorded failure in listed prints · ")+reason[1]+t(". Tjek kalibrering før næste print.",". Review calibration before printing again.")],
  ],t("Ingen fejlårsag eller forventet mangel med nok historik.","No recorded failure reason or predicted shortage with enough history."));
  const box=section(t("Inden start","Before starting"));
  if(spools.length) {
    const spool=select(box,t("Spole","Spool"),spools.map(s=>s.name+" · "+s.material));
    const need=input(box,t("Model inkl. støtte (g)","Model with supports (g)"),"","number");
    need.min="0.01";
    const reserve=input(box,t("Reserve (%)","Reserve (%)"),10,"number");
    live(box,()=>{
      const left=spools[spool.selectedIndex].left;
      if(!Number.isFinite(left)) return t("Ukendt rest","Remaining amount unknown");
      const diff=left-Math.ceil(need.value*(1+reserve.value/100));
      const chosen=spools[spool.selectedIndex], grams=Math.ceil(need.value*(1+reserve.value/100));
      const rate=s=>s.price/s.net;
      const cheaper=spools.filter(s=>s.material===chosen.material && s.left>=grams && s.net>0 && s.price>0 && rate(s)<rate(chosen)).sort((a,b)=>rate(a)-rate(b))[0];
      const saving=cheaper && chosen.net>0 ? t(" · Tjek kompatibilitet med "," · Verify compatibility with ")+cheaper.name+t(" · mulig besparelse "," · potential saving ")+app.money(grams*(rate(chosen)-rate(cheaper))) : "";
      return (diff<0?t("Mangler ","Short by "):t("Tilovers ","Remaining "))+Math.abs(diff).toFixed(1)+" g"+saving;
    });
  } else node(box,"p",t("Tilføj en spole for at kontrollere mængden.","Add a spool to check quantity."));
  const guide=section(t("Kalibrering","Calibration"));
  for(const label of [t("Rengør den afkølede plade","Clean the cooled plate"),t("Kontrollér materiale og dyseprofil","Verify material and nozzle profile"),t("Nivellér efter producentens vejledning","Level following the manufacturer's guide"),t("Test første lag og kontrollér vedhæftning","Test first layer and check adhesion")]) {
    const row=node(guide,"div");
    const check=node(row,"input");
    check.type="checkbox";
    check.style.width="24px";
    check.setAttribute("aria-label",label);
    node(row,"span",label);
  }
  const cam=section(t("Kameratjek","Camera check"));
  const cameras=printers.filter(p=>p.camera && h.states[p.camera]?.attributes.entity_picture);
  if(!cameras.length) node(cam,"p",t("Tilknyt et kamera til printeren.","Connect a printer camera."));
  else {
    node(cam,"p",t("Sammenligner to billeder med 15 sekunders mellemrum. Lys og frosne billeder kan snyde. Tjek selv printet.","Compares two frames 15 seconds apart. Lighting or frozen images can mislead. Inspect the print yourself."));
    const choice=select(cam,t("Printer","Printer"),cameras.map(p=>p.name));
    const result=node(cam,"output");
    const run=button(cam,t("Sammenlign","Compare"),async()=>{
      run.disabled=choice.disabled=true;
      const camera=cameras[choice.selectedIndex].camera;
      const sample=async()=>{
        const path=app._hass.states[camera]?.attributes.entity_picture;
        if(!path || !dialog.open) throw Error();
        const url=new URL(path,location.href);
        if(url.origin!==location.origin) throw Error();
        url.searchParams.set("t",String(Date.now()));
        const image=new Image();
        image.src=url.href;
        await image.decode();
        const canvas=document.createElement("canvas");
        canvas.width=64;
        canvas.height=48;
        const ctx=canvas.getContext("2d");
        ctx.drawImage(image,0,0,64,48);
        return ctx.getImageData(0,0,64,48).data;
      };
      try {
        result.textContent=t("Sammenligner…","Comparing…");
        const first=await sample();
        await new Promise(resolve=>setTimeout(resolve,15000));
        const score=difference(first,await sample());
        result.textContent=score.toFixed(2)+"% · "+(score<0.5?t("Mulig stilstand · kontrollér printeren","Possible stall · check printer"):t("Billedet ændrede sig","Image changed"));
      } catch { result.textContent=t("Kan ikke læse lokalt kamera.","Cannot read local camera."); }
      finally { run.disabled=choice.disabled=false; }
    });
  }
  notes(section(t("Modelbibliotek","Model library")),t("Model, profil og filnavn","Model, profile and file name"),"print.models");
}
