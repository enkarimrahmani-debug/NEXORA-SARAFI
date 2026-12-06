import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const nav = [
  { group: "عمومی", items: [["dashboard","▦","داشبورد"],["transactions","⇄","معاملات"],["customers","♙","مشتریان"],["rates","↗","نرخ ارز"]] },
  { group: "امور مالی", items: [["cash","▣","صندوق‌ها"],["accounting","▤","حسابداری"],["reports","▥","گزارش‌ها"]] },
  { group: "مدیریت", items: [["branches","⌂","شعبه‌ها"],["staff","♧","کارمندان و دسترسی"],["settings","⚙","تنظیمات"]] }
];
const rates = [{c:"USD",n:"دالر آمریکا",buy:"70.10",sell:"70.45",change:"+0.25%"},{c:"EUR",n:"یورو",buy:"75.20",sell:"75.80",change:"+0.12%"},{c:"PKR",n:"کلدار پاکستان",buy:"0.248",sell:"0.253",change:"−0.08%"},{c:"IRR",n:"تومان ایران",buy:"0.00155",sell:"0.00162",change:"+0.03%"}];
const deals = [{id:"NX-10482",name:"احمد رحیمی",type:"خرید دالر",amount:"2,500 USD",afn:"175,250",time:"۱۰:۴۲ قبل از ظهر",state:"تکمیل‌شده"},{id:"NX-10481",name:"فاطمه محمدی",type:"فروش یورو",amount:"1,200 EUR",afn:"90,960",time:"۱۰:۱۸ قبل از ظهر",state:"تکمیل‌شده"},{id:"NX-10480",name:"محمد نوری",type:"تبدیل ارز",amount:"50,000 PKR",afn:"12,550",time:"۰۹:۵۵ قبل از ظهر",state:"در انتظار"},{id:"NX-10479",name:"عبدالله صافی",type:"خرید دالر",amount:"800 USD",afn:"56,360",time:"۰۹:۲۱ قبل از ظهر",state:"تکمیل‌شده"}];
const money = (v) => new Intl.NumberFormat("en-US").format(v);
function DashboardApp({user,onLogout}){
 const [page,setPage]=useState("dashboard"), [dark,setDark]=useState(true), [lang,setLang]=useState("دری"), [query,setQuery]=useState(""), [showDeal,setShowDeal]=useState(false), [toast,setToast]=useState("");
 const [dealType,setDealType]=useState("خرید ارز");
 const [amount,setAmount]=useState("");
 const [organization,setOrganization]=useState(null);
 const [organizations,setOrganizations]=useState([]);
 const [dashboardData,setDashboardData]=useState(null);
 const [dataLoading,setDataLoading]=useState(true);
 const [dataError,setDataError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const response=await fetch("/api/me/context/",{credentials:"same-origin"});
    const context=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(context.detail||"دریافت اطلاعات سازمان ناموفق بود.");
    const list=context.organizations||[];
    if(active){setOrganizations(list);setOrganization(list[0]||null);}
   }catch(error){if(active)setDataError(error.message||"خطا در دریافت اطلاعات.");}
   finally{if(active)setDataLoading(false);}
  })();
  return ()=>{active=false;};
 },[]);
 React.useEffect(()=>{
  if(!organization?.id){setDashboardData(null);return;}
  let active=true;
  setDataLoading(true);setDataError("");
  (async()=>{
   try{
    const response=await fetch(`/api/organizations/${organization.id}/dashboard/`,{credentials:"same-origin"});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"دریافت داشبورد ناموفق بود.");
    if(active)setDashboardData(data);
   }catch(error){if(active)setDataError(error.message||"خطا در دریافت داشبورد.");}
   finally{if(active)setDataLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 const liveRates=(dashboardData?.latest_rates||[]).map(r=>({c:r.base_currency+" / "+r.quote_currency,n:"نرخ ثبت‌شده",buy:r.buy_rate,sell:r.sell_rate,change:"—"}));
 const liveDeals=(dashboardData?.recent_transactions||[]).map(t=>({
  id:t.reference,name:t.customer_name||"مشتری بدون ثبت",
  type:t.kind==="buy"?"خرید ارز":t.kind==="sell"?"فروش ارز":"تبدیل ارز",
  amount:t.from_amount+" "+t.from_currency,afn:t.to_amount+" "+t.to_currency,
  time:new Date(t.created_at).toLocaleTimeString("fa-AF",{hour:"2-digit",minute:"2-digit"}),
  state:t.status==="posted"?"ثبت‌شده":t.status==="reversed"?"برگشت‌شده":"پیش‌نویس"
 }));
 const number=(v)=>new Intl.NumberFormat("fa-AF").format(v||0);
 const filtered=useMemo(()=>liveDeals.filter(d=>(d.name+d.id+d.type).toLowerCase().includes(query.toLowerCase())),[query,liveDeals]);
 const title=nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[2]||"داشبورد";
 function notify(msg){setToast(msg);setTimeout(()=>setToast(""),2600)}
 const menu=(id,icon,label)=><button key={id} className={page===id?"nav-item active":"nav-item"} onClick={()=>setPage(id)}><span className="nav-icon">{icon}</span><span>{label}</span>{page===id&&<i/>}</button>;
 return <div className={dark?"app dark":"app light"} dir="rtl">
  <aside className="sidebar">
   <div className="brand"><div className="brand-mark">N</div><div><b>NEXORA</b><small>SARAFI MANAGEMENT</small></div></div>
   <div className="org-switch"><div className="org-avatar">ص</div><div className="org-meta"><b>{organization?.name||"سازمان انتخاب نشده"}</b><small>{organization?.branches?.length||0} شعبه قابل دسترسی</small></div><select aria-label="انتخاب سازمان" value={organization?.id||""} onChange={e=>setOrganization(organizations.find(item=>item.id===e.target.value)||null)}><option value="">انتخاب</option>{organizations.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
   <nav>{nav.map(g=><section className="nav-group" key={g.group}><label>{g.group}</label>{g.items.map(i=>menu(...i))}</section>)}</nav>
   <div className="sidebar-bottom"><div className="sync"><span className="pulse"/> سیستم آنلاین است <small>آخرین همگام‌سازی: همین حالا</small></div><button className="profile" onClick={onLogout}><div className="user-avatar">A</div><div><b>{[user?.first_name,user?.last_name].filter(Boolean).join(" ")||user?.username||"کاربر"}</b><small>{user?.is_superuser?"مدیر کل سیستم":user?.is_staff?"کارمند سیستم":"کاربر سازمان"}</small></div><span>•••</span></button></div>
  </aside>
  <main className="main">
   <header className="topbar"><div className="crumb"><span>{organization?.name||"NEXORA"}</span><b>/</b><strong>{title}</strong></div><div className="top-actions"><span className="date">یک‌شنبه، ۱۵ قوس ۱۴۰۵</span><button className="icon-btn" onClick={()=>setDark(!dark)} title="تغییر پوسته">{dark?"☼":"☾"}</button><select value={lang} onChange={e=>setLang(e.target.value)} aria-label="زبان"><option>دری</option><option>پشتو</option><option>English</option></select><button className="icon-btn notice" onClick={()=>notify("اعلان تازه‌ای وجود ندارد")}>♧<i/></button></div></header>
   <div className="content">
    <div className="page-heading"><div><div className="eyebrow">مرکز مدیریت مالی</div><h1>{title}</h1><p>{organization?`خوش آمدید؛ اطلاعات ${organization.name} از سرور دریافت می‌شود.`:"برای این حساب هنوز سازمان فعالی ثبت نشده است."}</p>{dataLoading&&<small>در حال دریافت اطلاعات زنده…</small>}{dataError&&<small className="auth-error">{dataError}</small>}</div><div className="heading-actions"><button className="btn secondary" onClick={()=>notify("گزارش آماده چاپ نیست؛ این نسخه نمایشی است")}>⇩ <span>دریافت گزارش</span></button>{page==="dashboard"||page==="transactions"?<button className="btn primary" onClick={()=>setShowDeal(true)}>＋ <span>ثبت معامله جدید</span></button>:<button className="btn primary" onClick={()=>notify("این عملیات پس از اتصال به دیتابیس فعال می‌شود.")}>＋ <span>افزودن مورد</span></button> }</div></div>
    {!organization&&!dataLoading?<OrganizationSetup onCreated={async()=>{const response=await fetch("/api/me/context/",{credentials:"same-origin"});const context=await response.json();setOrganizations(context.organizations||[]);setOrganization(context.organizations?.[0]||null);}}/>:page==="dashboard"?<>
     <div className="stats">
      <Stat icon="⇄" label="معاملات امروز" value={number(dashboardData?.summary?.transactions_today)} suffix="معامله" trend="زنده" sub="بر اساس ثبت سرور" />
      <Stat icon="▣" label="صندوق‌های فعال" value={number(dashboardData?.summary?.active_cashboxes)} suffix="صندوق" trend="زنده" sub="در شعب قابل دسترسی" />
      <Stat icon="↗" label="معاملات ثبت‌شده" value={number(dashboardData?.summary?.transactions_posted)} suffix="معامله" trend="زنده" sub="ثبت‌شده در دفتر مالی" />
      <Stat icon="♙" label="مشتریان فعال" value={number(dashboardData?.summary?.active_customers)} suffix="نفر" trend="زنده" sub="مشتریان سازمان" />
     </div>
     <div className="dashboard-grid">
      <section className="panel chart-panel"><div className="panel-head"><div><h3>فعالیت معاملات</h3><p>نمایش روند روزانه پس از تکمیل API تاریخچه</p></div><select><option>این هفته</option><option>این ماه</option></select></div><div className="chart-legend"><span><i className="dot gold"/> خرید ارز</span><span><i className="dot blue"/> فروش ارز</span></div><div className="chart"><div className="y-labels"><span>۱۰۰</span><span>۷۵</span><span>۵۰</span><span>۲۵</span><span>۰</span></div><div className="chart-area"><div className="gridlines"><i/><i/><i/><i/><i/></div><svg viewBox="0 0 700 220" preserveAspectRatio="none" role="img" aria-label="نمودار فعالیت هفت روزه"><defs><linearGradient id="goldFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#d9ad62" stopOpacity=".25"/><stop offset="1" stopColor="#d9ad62" stopOpacity="0"/></linearGradient></defs><path d="M0 165 C55 150 65 110 115 125 S185 165 230 110 S305 85 350 105 S420 70 465 92 S535 120 580 60 S650 65 700 28 L700 220 L0 220Z" fill="url(#goldFill)"/><path d="M0 165 C55 150 65 110 115 125 S185 165 230 110 S305 85 350 105 S420 70 465 92 S535 120 580 60 S650 65 700 28" fill="none" stroke="#d9ad62" strokeWidth="3" vectorEffect="non-scaling-stroke"/><path d="M0 190 C55 180 75 155 115 170 S185 130 230 155 S305 145 350 155 S420 120 465 140 S535 155 580 120 S650 130 700 105" fill="none" stroke="#6a9acb" strokeWidth="2.5" vectorEffect="non-scaling-stroke" strokeDasharray="5 4"/></svg><div className="x-labels"><span>دوشنبه</span><span>سه‌شنبه</span><span>چهارشنبه</span><span>پنج‌شنبه</span><span>جمعه</span><span>شنبه</span><span>یک‌شنبه</span></div></div></div></section>
      <section className="panel rates-panel"><div className="panel-head"><div><h3>نرخ ارزها</h3><p>آخرین نرخ‌های ثبت‌شده در سرور</p></div><button className="text-btn" onClick={()=>setPage("rates")}>مشاهده همه ←</button></div><div className="rate-list">{liveRates.map(r=><div className="rate-row" key={r.c}><div className="currency-badge">{r.c.slice(0,1)}</div><div className="rate-name"><b>{r.c}</b><small>{r.n}</small></div><div className="rate-values"><b>{r.buy}</b><small>خرید / {r.sell} فروش</small></div><span className={r.change.includes("−")?"down":"up"}>{r.change}</span></div>)}</div><div className="rate-foot">{liveRates.length?"نرخ‌ها از دیتابیس سازمان دریافت شده‌اند.":"هنوز نرخی برای این سازمان ثبت نشده است."}</div></section>
     </div>
     <section className="panel transactions-panel"><div className="panel-head"><div><h3>آخرین معاملات</h3><p>معاملات واقعی ثبت‌شده در سرور</p></div><div className="table-tools"><input placeholder="جست‌وجوی مشتری یا شماره..." value={query} onChange={e=>setQuery(e.target.value)}/><button className="text-btn" onClick={()=>setPage("transactions")}>تمام معاملات ←</button></div></div><Deals rows={filtered}/></section>
    </>:<ModulePage page={page} query={query} setQuery={setQuery} notify={notify} />}
    <footer>© ۱۴۰۵ NEXORA SARAFI <span>{dashboardData?"اطلاعات داشبورد از API دریافت شده است":"در انتظار اتصال به اطلاعات سازمان"}</span></footer>
   </div>
  </main>
  {showDeal&&<div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&setShowDeal(false)}><div className="modal"><div className="modal-head"><div><h2>ثبت معامله جدید</h2><p>فرم نمایشی؛ هنوز به عملیات مالی وصل نیست.</p></div><button className="icon-btn" onClick={()=>setShowDeal(false)}>×</button></div><label>نوع معامله</label><select value={dealType} onChange={e=>setDealType(e.target.value)}><option>خرید ارز</option><option>فروش ارز</option><option>تبدیل ارز</option></select><label>مبلغ معامله</label><input value={amount} onChange={e=>setAmount(e.target.value)} placeholder="مثلاً ۱۰۰۰"/><label>ارز</label><select><option>USD — دالر آمریکا</option><option>EUR — یورو</option><option>PKR — کلدار پاکستان</option></select><div className="modal-actions"><button className="btn secondary" onClick={()=>setShowDeal(false)}>انصراف</button><button className="btn primary" onClick={()=>{setShowDeal(false);setAmount("");notify("این فرم نمایشی است؛ معامله در دیتابیس ثبت نشد.")}}>ادامه</button></div></div></div>}
  {toast&&<div className="toast">✓ {toast}</div>}
 </div>
}

const moduleRows = {
 transactions:{desc:"فهرست معاملات خرید، فروش و تبدیل ارز",search:"جست‌وجوی شماره معامله یا مشتری",headers:["شماره","مشتری","نوع معامله","مقدار","معادل AFN","زمان","وضعیت"],rows:deals.map(d=>[d.id,d.name,d.type,d.amount,d.afn+" AFN",d.time,d.state])},
 customers:{desc:"مدیریت مشخصات و سوابق مشتریان صرافی",search:"جست‌وجوی نام یا شماره تماس",headers:["کد مشتری","نام مشتری","شماره تماس","نوع مشتری","آخرین مراجعه","وضعیت"],rows:[["CU-0012","احمد رحیمی","۰۷۰۰۱۲۳۴۵۶","عادی","امروز","فعال"],["CU-0011","فاطمه محمدی","۰۷۹۹۱۲۳۴۵۶","تجاری","دیروز","فعال"],["CU-0010","محمد نوری","۰۷۸۸۱۲۳۴۵۶","عادی","۲ روز قبل","فعال"],["CU-0009","عبدالله صافی","۰۷۷۷۱۲۳۴۵۶","VIP","۵ روز قبل","فعال"]]},
 rates:{desc:"مدیریت نرخ خرید و فروش ارزها",search:"جست‌وجوی کد یا نام ارز",headers:["کد","نام ارز","نرخ خرید","نرخ فروش","تغییر","وضعیت"],rows:rates.map(r=>[r.c,r.n,r.buy,r.sell,r.change,"فعال"])},
 cash:{desc:"نمای کلی صندوق‌ها و موجودی به تفکیک ارز",search:"جست‌وجوی صندوق یا شعبه",headers:["نام صندوق","شعبه","مسئول","ارز","موجودی","وضعیت"],rows:[["صندوق اصلی","مرکزی","احمدی","AFN","۱,۲۵۰,۰۰۰","فعال"],["صندوق دالر","مرکزی","رحمانی","USD","۸,۴۰۰","فعال"],["صندوق یورو","مرکزی","محمدی","EUR","۳,۲۰۰","فعال"],["صندوق فرعی","کارته نو","نوری","AFN","۴۸۰,۰۰۰","فعال"]]},
 accounting:{desc:"نمای کلی اسناد و ثبت‌های حسابداری",search:"جست‌وجوی شماره سند",headers:["شماره سند","شرح","تاریخ","بدهکار","بستانکار","وضعیت"],rows:[["JV-00218","ثبت معاملات روز","امروز","۲۵۰,۰۰۰","۲۵۰,۰۰۰","متوازن"],["JV-00217","هزینه عملیاتی","دیروز","۱۲,۰۰۰","۱۲,۰۰۰","متوازن"],["JV-00216","انتقال بین صندوق‌ها","دیروز","۸۰,۰۰۰","۸۰,۰۰۰","متوازن"]]},
 reports:{desc:"گزارش‌های مدیریتی و مالی صرافی",search:"جست‌وجوی گزارش",headers:["نام گزارش","دوره","آخرین به‌روزرسانی","فرمت","وضعیت"],rows:[["گزارش معاملات","روزانه","امروز · ۱۱:۰۰","PDF","آماده‌سازی نشده"],["گزارش موجودی صندوق","روزانه","امروز · ۱۱:۰۰","Excel","آماده‌سازی نشده"],["گزارش عملکرد شعبه","ماهانه","۱ قوس ۱۴۰۵","PDF","آماده‌سازی نشده"]]},
 branches:{desc:"مدیریت شعب مستقل در هر سازمان صرافی",search:"جست‌وجوی نام یا کد شعبه",headers:["کد شعبه","نام شعبه","شهر","مدیر شعبه","کارمندان","وضعیت"],rows:[["BR-001","شعبه مرکزی","کابل","—","۸","فعال"],["BR-002","شعبه کارته نو","کابل","—","۴","فعال"],["BR-003","شعبه هرات","هرات","—","۶","فعال"]]},
 staff:{desc:"مدیریت کاربران، نقش‌ها و سطح دسترسی",search:"جست‌وجوی نام کارمند",headers:["نام کارمند","نام کاربری","نقش","شعبه","آخرین ورود","وضعیت"],rows:[["احمد رحمانی","admin","مدیر اصلی","همه شعب","امروز","فعال"],["فرید احمدی","fahmadi","مدیر شعبه","مرکزی","امروز","فعال"],["مریم محمدی","mmohammadi","صندوق‌دار","کارته نو","دیروز","فعال"]]},
 settings:{desc:"تنظیمات عمومی سازمان و ترجیحات سیستم",search:"",headers:["تنظیم","مقدار فعلی","توضیح"],rows:[["نام سازمان","صرافی نمونه","نام نمایشی سازمان"],["زبان پیش‌فرض","دری","زبان رابط کاربری"],["منطقه زمانی","Asia/Kabul","زمان محلی افغانستان"],["واحد پول پایه","AFN","واحد گزارش‌دهی"]]}
};
function ModulePage({page,query,setQuery,notify}){
 const data=moduleRows[page]||moduleRows.transactions;
 const [filter,setFilter]=useState("همه");
 const rows=data.rows.filter(row=>row.join(" ").toLowerCase().includes(query.toLowerCase())).filter(row=>filter==="همه"||row[row.length-1]===filter);
 const icon=nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[1]||"▦";
 return <div className="module-content">
  <div className="module-intro"><div className="module-icon">{icon}</div><div><h2>{nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[2]}</h2><p>{data.desc}</p></div></div>
  <div className="stats module-stats"><Stat icon="▤" label="تعداد موارد نمایشی" value={String(data.rows.length).padStart(2,"0")} suffix="مورد" trend="نمونه" sub="اطلاعات آزمایشی رابط"/><Stat icon="◷" label="وضعیت داده‌ها" value="Demo" suffix="" trend="محلی" sub="هنوز به API وصل نیست"/><Stat icon="⌂" label="دامنه اطلاعات" value="سازمانی" suffix="" trend="چندشعبه‌ای" sub="با جداسازی شعبه‌ها در طراحی"/></div>
  <section className="panel"><div className="panel-head"><div><h3>فهرست {nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[2]}</h3><p>اطلاعات نمونه برای بررسی چیدمان و تجربه کاربری</p></div><div className="table-tools">{data.search&&<input placeholder={data.search} value={query} onChange={e=>setQuery(e.target.value)}/>}<select value={filter} onChange={e=>setFilter(e.target.value)}><option>همه</option><option>فعال</option><option>تکمیل‌شده</option><option>در انتظار</option></select></div></div>
  <div className="table-wrap"><table><thead><tr>{data.headers.map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{j===row.length-1?<span className={["فعال","تکمیل‌شده","متوازن"].includes(v)?"pill done":"pill pending"}>{v}</span>:<b className={j===0?"mono":""}>{v}</b>}</td>)}</tr>)}</tbody></table>{!rows.length&&<div className="empty">موردی با این مشخصات پیدا نشد.</div>}</div>
  <div className="module-note">این داده‌ها فقط برای نمایش چیدمان هستند؛ هیچ تغییر یا عملیات مالی در دیتابیس ثبت نمی‌شود.</div></section>
  <div className="module-shortcuts"><button className="btn secondary" onClick={()=>notify("فیلترهای پیشرفته در مرحله بعد اضافه می‌شود.")}>تنظیم فیلترها</button><button className="btn secondary" onClick={()=>notify("خروجی فایل پس از اتصال API فعال می‌شود.")}>دریافت خروجی</button></div>
 </div>
}



function OrganizationSetup({onCreated}){
 const [name,setName]=useState("");
 const [branch,setBranch]=useState("شعبه مرکزی");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 async function submit(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch("/api/organizations/",{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({name,main_branch_name:branch})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ساخت سازمان انجام نشد.");
   await onCreated();
  }catch(err){setError(err.message||"خطا در ساخت سازمان.");}
  finally{setBusy(false);}
 }
 return <section className="panel" style={{maxWidth:620,margin:"30px auto",padding:28}}>
  <h2>ساخت سازمان صرافی</h2>
  <p>برای شروع کار NEXORA، نام صرافی و شعبه نخست را ثبت کنید. شما مدیر اصلی این سازمان خواهید شد.</p>
  <form onSubmit={submit} style={{display:"grid",gap:12}}>
   <label>نام صرافی</label><input value={name} onChange={e=>setName(e.target.value)} required placeholder="مثلاً صرافی آریانا"/>
   <label>نام شعبه نخست</label><input value={branch} onChange={e=>setBranch(e.target.value)} required/>
   {error&&<div className="auth-error">{error}</div>}
   <button className="btn primary" disabled={busy}>{busy?"در حال ساخت…":"ایجاد سازمان و شروع کار"}</button>
  </form>
 </section>;
}

function Stat({icon,label,value,suffix,trend,sub}){return <div className="stat-card"><div className="stat-top"><span>{label}</span><i>{icon}</i></div><div className="stat-value">{value}<small>{suffix}</small></div><div className="stat-bottom"><b>{trend}</b><span>{sub}</span></div></div>}
function Deals({rows}){return <div className="table-wrap"><table><thead><tr><th>شماره معامله</th><th>مشتری</th><th>نوع معامله</th><th>مقدار</th><th>معادل افغانی</th><th>زمان</th><th>وضعیت</th></tr></thead><tbody>{rows.map(d=><tr key={d.id}><td className="mono">{d.id}</td><td><b>{d.name}</b></td><td>{d.type}</td><td className="mono">{d.amount}</td><td className="mono">{d.afn} AFN</td><td>{d.time}</td><td><span className={["تکمیل‌شده","ثبت‌شده"].includes(d.state)?"pill done":"pill pending"}>{d.state}</span></td></tr>)}</tbody></table>{!rows.length&&<div className="empty">موردی پیدا نشد.</div>}</div>}

function App(){
 const [user,setUser]=useState(null),[checking,setChecking]=useState(true),[error,setError]=useState("");
 const [username,setUsername]=useState(""),[password,setPassword]=useState(""),[busy,setBusy]=useState(false);
 async function request(path,options={}){
  const response=await fetch(path,{credentials:"same-origin",...options});
  const data=await response.json().catch(()=>({detail:"پاسخ سرور قابل خواندن نیست."}));
  if(!response.ok) throw new Error(data.detail||"درخواست ناموفق بود.");
  return data;
 }
 React.useEffect(()=>{(async()=>{try{const data=await request("/api/auth/me/");setUser(data.user)}catch(e){setUser(null)}finally{setChecking(false)}})()},[]);
 async function loginUser(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   const csrf=await request("/api/auth/csrf/");
   const data=await request("/api/auth/login/",{method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({username,password})});
   setUser(data.user);setPassword("");
  }catch(err){setError(err.message||"ورود انجام نشد.");}finally{setBusy(false)}
 }
 async function logoutUser(){
  try{const csrf=await request("/api/auth/csrf/");await request("/api/auth/logout/",{method:"POST",headers:{"X-CSRFToken":csrf.csrfToken}});setUser(null);setPassword("");}
  catch(err){setError(err.message||"خروج انجام نشد.");}
 }
 if(checking)return <div className="auth-screen" dir="rtl"><div className="auth-card"><div className="brand-mark">N</div><h2>در حال بررسی نشست کاربری</h2><p>لطفاً چند لحظه صبر کنید…</p></div></div>;
 if(!user)return <div className="auth-screen" dir="rtl"><form className="auth-card" onSubmit={loginUser}>
  <div className="auth-brand"><div className="brand-mark">N</div><div><b>NEXORA</b><small>SARAFI MANAGEMENT</small></div></div>
  <div className="auth-kicker">سامانه مدیریت صرافی</div><h1>ورود به حساب کاربری</h1><p className="auth-desc">برای دسترسی به محیط مدیریت، مشخصات حساب خود را وارد کنید.</p>
  <label htmlFor="login-username">نام کاربری</label><input id="login-username" autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} placeholder="نام کاربری خود را وارد کنید" required/>
  <label htmlFor="login-password">رمز عبور</label><input id="login-password" type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="رمز عبور" required/>
  {error&&<div className="auth-error" role="alert">{error}</div>}
  <button className="auth-submit" disabled={busy}>{busy?"در حال ورود…":"ورود به سیستم"}</button>
  <div className="auth-foot">اتصال امن با نشست کاربری و محافظت CSRF</div>
 </form></div>;
 return <DashboardApp user={user} onLogout={logoutUser}/>;
}
createRoot(document.getElementById("root")).render(<App/>);
