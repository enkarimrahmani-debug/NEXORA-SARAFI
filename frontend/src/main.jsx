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
function App(){
 const [page,setPage]=useState("dashboard"), [dark,setDark]=useState(true), [lang,setLang]=useState("دری"), [query,setQuery]=useState(""), [showDeal,setShowDeal]=useState(false), [toast,setToast]=useState("");
 const [dealType,setDealType]=useState("خرید ارز");
 const [amount,setAmount]=useState("");
 const filtered=useMemo(()=>deals.filter(d=>(d.name+d.id+d.type).toLowerCase().includes(query.toLowerCase())),[query]);
 const title=nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[2]||"داشبورد";
 function notify(msg){setToast(msg);setTimeout(()=>setToast(""),2600)}
 const menu=(id,icon,label)=><button key={id} className={page===id?"nav-item active":"nav-item"} onClick={()=>setPage(id)}><span className="nav-icon">{icon}</span><span>{label}</span>{page===id&&<i/>}</button>;
 return <div className={dark?"app dark":"app light"} dir="rtl">
  <aside className="sidebar">
   <div className="brand"><div className="brand-mark">N</div><div><b>NEXORA</b><small>SARAFI MANAGEMENT</small></div></div>
   <div className="org-switch"><div className="org-avatar">ص</div><div className="org-meta"><b>صرافی نمونه</b><small>شعبه مرکزی · کابل</small></div><span>⌄</span></div>
   <nav>{nav.map(g=><section className="nav-group" key={g.group}><label>{g.group}</label>{g.items.map(i=>menu(...i))}</section>)}</nav>
   <div className="sidebar-bottom"><div className="sync"><span className="pulse"/> سیستم آنلاین است <small>آخرین همگام‌سازی: همین حالا</small></div><button className="profile" onClick={()=>notify("بخش حساب کاربری در نسخه بعدی فعال می‌شود")}><div className="user-avatar">A</div><div><b>مدیر سیستم</b><small>مدیر اصلی صرافی</small></div><span>•••</span></button></div>
  </aside>
  <main className="main">
   <header className="topbar"><div className="crumb"><span>صرافی نمونه</span><b>/</b><strong>{title}</strong></div><div className="top-actions"><span className="date">یک‌شنبه، ۱۵ قوس ۱۴۰۵</span><button className="icon-btn" onClick={()=>setDark(!dark)} title="تغییر پوسته">{dark?"☼":"☾"}</button><select value={lang} onChange={e=>setLang(e.target.value)} aria-label="زبان"><option>دری</option><option>پشتو</option><option>English</option></select><button className="icon-btn notice" onClick={()=>notify("اعلان تازه‌ای وجود ندارد")}>♧<i/></button></div></header>
   <div className="content">
    <div className="page-heading"><div><div className="eyebrow">مرکز مدیریت مالی</div><h1>{title}</h1><p>خوش آمدید! وضعیت صرافی خود را در یک نگاه بررسی کنید.</p></div><div className="heading-actions"><button className="btn secondary" onClick={()=>notify("گزارش آماده چاپ نیست؛ این نسخه نمایشی است")}>⇩ <span>دریافت گزارش</span></button><button className="btn primary" onClick={()=>setShowDeal(true)}>＋ <span>ثبت معامله جدید</span></button></div></div>
    {page==="dashboard"?<>
     <div className="stats">
      <Stat icon="⇄" label="مجموع معاملات امروز" value="۱۲۸" suffix="معامله" trend="+۱۲.۸٪" sub="نسبت به روز گذشته" />
      <Stat icon="▣" label="موجودی کل صندوق" value="۲,۴۸۰,۵۰۰" suffix="AFN" trend="+۴.۲٪" sub="مجموع صندوق‌های فعال" />
      <Stat icon="↗" label="درآمد امروز" value="۱۸,۴۵۰" suffix="AFN" trend="+۸.۴٪" sub="نسبت به روز گذشته" />
      <Stat icon="♙" label="مشتریان فعال" value="۱,۸۴۲" suffix="نفر" trend="+۲.۱٪" sub="مشتریان ثبت‌شده" />
     </div>
     <div className="dashboard-grid">
      <section className="panel chart-panel"><div className="panel-head"><div><h3>فعالیت معاملات</h3><p>روند معاملات در هفت روز گذشته</p></div><select><option>این هفته</option><option>این ماه</option></select></div><div className="chart-legend"><span><i className="dot gold"/> خرید ارز</span><span><i className="dot blue"/> فروش ارز</span></div><div className="chart"><div className="y-labels"><span>۱۰۰</span><span>۷۵</span><span>۵۰</span><span>۲۵</span><span>۰</span></div><div className="chart-area"><div className="gridlines"><i/><i/><i/><i/><i/></div><svg viewBox="0 0 700 220" preserveAspectRatio="none" role="img" aria-label="نمودار فعالیت هفت روزه"><defs><linearGradient id="goldFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#d9ad62" stopOpacity=".25"/><stop offset="1" stopColor="#d9ad62" stopOpacity="0"/></linearGradient></defs><path d="M0 165 C55 150 65 110 115 125 S185 165 230 110 S305 85 350 105 S420 70 465 92 S535 120 580 60 S650 65 700 28 L700 220 L0 220Z" fill="url(#goldFill)"/><path d="M0 165 C55 150 65 110 115 125 S185 165 230 110 S305 85 350 105 S420 70 465 92 S535 120 580 60 S650 65 700 28" fill="none" stroke="#d9ad62" strokeWidth="3" vectorEffect="non-scaling-stroke"/><path d="M0 190 C55 180 75 155 115 170 S185 130 230 155 S305 145 350 155 S420 120 465 140 S535 155 580 120 S650 130 700 105" fill="none" stroke="#6a9acb" strokeWidth="2.5" vectorEffect="non-scaling-stroke" strokeDasharray="5 4"/></svg><div className="x-labels"><span>دوشنبه</span><span>سه‌شنبه</span><span>چهارشنبه</span><span>پنج‌شنبه</span><span>جمعه</span><span>شنبه</span><span>یک‌شنبه</span></div></div></div></section>
      <section className="panel rates-panel"><div className="panel-head"><div><h3>نرخ ارزها</h3><p>نرخ‌های نمونه برای نمایش رابط</p></div><button className="text-btn" onClick={()=>setPage("rates")}>مشاهده همه ←</button></div><div className="rate-list">{rates.map(r=><div className="rate-row" key={r.c}><div className="currency-badge">{r.c.slice(0,1)}</div><div className="rate-name"><b>{r.c}</b><small>{r.n}</small></div><div className="rate-values"><b>{r.buy}</b><small>خرید / {r.sell} فروش</small></div><span className={r.change.includes("−")?"down":"up"}>{r.change}</span></div>)}</div><div className="rate-foot">نرخ‌ها نمایشی‌اند و به بازار زنده وصل نیستند.</div></section>
     </div>
     <section className="panel transactions-panel"><div className="panel-head"><div><h3>آخرین معاملات</h3><p>فعالیت‌های ثبت‌شده اخیر</p></div><div className="table-tools"><input placeholder="جست‌وجوی مشتری یا شماره..." value={query} onChange={e=>setQuery(e.target.value)}/><button className="text-btn" onClick={()=>setPage("transactions")}>تمام معاملات ←</button></div></div><Deals rows={filtered}/></section>
    </>:<section className="panel module-panel"><div className="module-icon">{nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[1]||"▦"}</div><h2>{title}</h2><p>ساختار این بخش در حال آماده‌سازی است. طراحی و اجزای آن به‌صورت یکپارچه با داشبورد تکمیل می‌شود.</p><button className="btn primary" onClick={()=>setPage("dashboard")}>بازگشت به داشبورد</button></section>}
    <footer>© ۱۴۰۵ NEXORA SARAFI <span>نسخه رابط کاربری · داده‌های نمایشی</span></footer>
   </div>
  </main>
  {showDeal&&<div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&setShowDeal(false)}><div className="modal"><div className="modal-head"><div><h2>ثبت معامله جدید</h2><p>فرم نمایشی؛ هنوز به عملیات مالی وصل نیست.</p></div><button className="icon-btn" onClick={()=>setShowDeal(false)}>×</button></div><label>نوع معامله</label><select value={dealType} onChange={e=>setDealType(e.target.value)}><option>خرید ارز</option><option>فروش ارز</option><option>تبدیل ارز</option></select><label>مبلغ معامله</label><input value={amount} onChange={e=>setAmount(e.target.value)} placeholder="مثلاً ۱۰۰۰"/><label>ارز</label><select><option>USD — دالر آمریکا</option><option>EUR — یورو</option><option>PKR — کلدار پاکستان</option></select><div className="modal-actions"><button className="btn secondary" onClick={()=>setShowDeal(false)}>انصراف</button><button className="btn primary" onClick={()=>{setShowDeal(false);setAmount("");notify("این فرم نمایشی است؛ معامله در دیتابیس ثبت نشد.")}}>ادامه</button></div></div></div>}
  {toast&&<div className="toast">✓ {toast}</div>}
 </div>
}
function Stat({icon,label,value,suffix,trend,sub}){return <div className="stat-card"><div className="stat-top"><span>{label}</span><i>{icon}</i></div><div className="stat-value">{value}<small>{suffix}</small></div><div className="stat-bottom"><b>{trend}</b><span>{sub}</span></div></div>}
function Deals({rows}){return <div className="table-wrap"><table><thead><tr><th>شماره معامله</th><th>مشتری</th><th>نوع معامله</th><th>مقدار</th><th>معادل افغانی</th><th>زمان</th><th>وضعیت</th></tr></thead><tbody>{rows.map(d=><tr key={d.id}><td className="mono">{d.id}</td><td><b>{d.name}</b></td><td>{d.type}</td><td className="mono">{d.amount}</td><td className="mono">{d.afn} AFN</td><td>{d.time}</td><td><span className={d.state==="تکمیل‌شده"?"pill done":"pill pending"}>{d.state}</span></td></tr>)}</tbody></table>{!rows.length&&<div className="empty">موردی پیدا نشد.</div>}</div>}
createRoot(document.getElementById("root")).render(<App/>);
