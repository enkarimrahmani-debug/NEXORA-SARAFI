import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const nav = [
  { group: "عمومی", items: [["dashboard","▦","داشبورد"],["transactions","⇄","معاملات"],["customers","♙","مشتریان"],["rates","↗","نرخ ارز"]] },
  { group: "حواله و نمایندگان", items: [["remittances","⇢","حواله‌ها"],["agents","♙","نمایندگان"],["agent-settlements","⇄","تسویه نمایندگان"]] },
  { group: "امور مالی", items: [["cash","▣","صندوق‌ها"],["cash-vouchers","▧","مصارف و عواید"],["banking","▰","حساب‌های بانکی"],["bank-reconciliation","⇄","تطبیق صورت‌حساب بانک"],["cash-counts","◉","شمارش صندوق"],["cash-shifts","◷","شیفت صندوق‌دار"],["accounting","▤","حسابداری"],["journals","▧","اسناد حسابداری"],["reports","▥","گزارش‌ها"],["audit","◷","رویدادهای امنیتی"]] },
  { group: "مدیریت", items: [["branches","⌂","شعبه‌ها"],["staff","♧","کارمندان و دسترسی"],["settings","⚙","تنظیمات"]] }
];
function DashboardApp({user,onLogout}){
 const [page,setPage]=useState("dashboard"), [dark,setDark]=useState(true), [query,setQuery]=useState(""), [showDeal,setShowDeal]=useState(false), [toast,setToast]=useState("");
 const [showCustomer,setShowCustomer]=useState(false), [showRate,setShowRate]=useState(false), [showCashbox,setShowCashbox]=useState(false), [showBranch,setShowBranch]=useState(false), [showStaff,setShowStaff]=useState(false);

 const [organization,setOrganization]=useState(null);
 const [organizations,setOrganizations]=useState([]);
 const [dashboardData,setDashboardData]=useState(null);
 const [dataLoading,setDataLoading]=useState(true);
 const [dataError,setDataError]=useState("");
 const [refreshKey,setRefreshKey]=useState(0);
 const [selectedBranchId,setSelectedBranchId]=useState("");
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
    const dashboardUrl="/api/organizations/"+organization.id+"/dashboard/"+(selectedBranchId?"?branch_id="+encodeURIComponent(selectedBranchId):"");
    const response=await fetch(dashboardUrl,{credentials:"same-origin"});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"دریافت داشبورد ناموفق بود.");
    if(active)setDashboardData(data);
   }catch(error){if(active)setDataError(error.message||"خطا در دریافت داشبورد.");}
   finally{if(active)setDataLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id,selectedBranchId,refreshKey]);
 React.useEffect(()=>{setSelectedBranchId("");},[organization?.id]);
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
   <div className="sidebar-bottom"><div className="sync"><span className="pulse"/> اتصال به سرور فعال است <small>همگام‌سازی آفلاین در مرحله توسعه</small></div><button className="profile" onClick={onLogout}><div className="user-avatar">A</div><div><b>{[user?.first_name,user?.last_name].filter(Boolean).join(" ")||user?.username||"کاربر"}</b><small>{user?.is_superuser?"مدیر کل سیستم":user?.is_staff?"کارمند سیستم":"کاربر سازمان"}</small></div><span>•••</span></button></div>
  </aside>
  <main className="main">
   <header className="topbar"><div className="crumb"><span>{organization?.name||"NEXORA"}</span><b>/</b><strong>{title}</strong></div><div className="top-actions"><span className="date">{new Date().toLocaleDateString("fa-AF",{weekday:"long",year:"numeric",month:"long",day:"numeric"})}</span><select aria-label="انتخاب شعبه" value={selectedBranchId} onChange={e=>setSelectedBranchId(e.target.value)}><option value="">تمام شعب</option>{(organization?.branches||[]).map(branch=><option key={branch.id} value={branch.id}>{branch.name}</option>)}</select><button className="icon-btn" onClick={()=>setDark(!dark)} title="تغییر پوسته">{dark?"☼":"☾"}</button><button className="icon-btn" onClick={()=>notify("رابط فعلاً به زبان دری است؛ پشتو و انگلیسی در مرحله بعد اضافه می‌شوند.")}>دری</button><button className="icon-btn notice" onClick={()=>notify("اعلان تازه‌ای وجود ندارد")}>♧<i/></button></div></header>
   <div className="content">
    <div className="page-heading"><div><div className="eyebrow">مرکز مدیریت مالی</div><h1>{title}</h1><p>{organization?`خوش آمدید؛ اطلاعات ${organization.name} از سرور دریافت می‌شود.`:"برای این حساب هنوز سازمان فعالی ثبت نشده است."}</p>{dataLoading&&<small>در حال دریافت اطلاعات زنده…</small>}{dataError&&<small className="auth-error">{dataError}</small>}</div><div className="heading-actions"><button className="btn secondary" onClick={()=>window.print()}>⇩ <span>چاپ / ذخیره گزارش</span></button>{page==="dashboard"||page==="transactions"?<button className="btn primary" onClick={()=>setShowDeal(true)}>＋ <span>ثبت معامله جدید</span></button>:page==="customers"?<button className="btn primary" onClick={()=>setShowCustomer(true)}>＋ <span>ثبت مشتری</span></button>:page==="rates"?<button className="btn primary" onClick={()=>setShowRate(true)}>＋ <span>ثبت نرخ ارز</span></button>:page==="cash"?<button className="btn primary" onClick={()=>setShowCashbox(true)}>＋ <span>ایجاد صندوق</span></button>:page==="banking"?<button className="btn primary" onClick={()=>setShowBankAccountCreate(true)}>＋ <span>ثبت حساب بانکی</span></button>:page==="bank-reconciliation"?<button className="btn primary" onClick={()=>setShowBankReconciliation(true)}>＋ <span>ثبت صورت‌حساب</span></button>:page==="cash-vouchers"?<button className="btn primary" onClick={()=>setShowCashVoucher(true)}>＋ <span>ثبت مصرف / عاید</span></button>:page==="branches"?<button className="btn primary" onClick={()=>setShowBranch(true)}>＋ <span>ایجاد شعبه</span></button>:page==="staff"?<button className="btn primary" onClick={()=>setShowStaff(true)}>＋ <span>افزودن کارمند</span></button>:<button className="btn primary" onClick={()=>notify("فرم این بخش در مرحله بعد تکمیل می‌شود.")}>＋ <span>افزودن مورد</span></button> }</div></div>
    {!organization&&!dataLoading?<OrganizationSetup onCreated={async()=>{const response=await fetch("/api/me/context/",{credentials:"same-origin"});const context=await response.json();setOrganizations(context.organizations||[]);setOrganization(context.organizations?.[0]||null);}}/>:page==="dashboard"?<>
     <div className="stats">
      <Stat icon="⇄" label="معاملات امروز" value={number(dashboardData?.summary?.transactions_today)} suffix="معامله" trend="زنده" sub="بر اساس ثبت سرور" />
      <Stat icon="▣" label="صندوق‌های فعال" value={number(dashboardData?.summary?.active_cashboxes)} suffix="صندوق" trend="زنده" sub="در شعب قابل دسترسی" />
      <Stat icon="↗" label="معاملات ثبت‌شده" value={number(dashboardData?.summary?.transactions_posted)} suffix="معامله" trend="زنده" sub="ثبت‌شده در دفتر مالی" />
      <Stat icon="♙" label="مشتریان فعال" value={number(dashboardData?.summary?.active_customers)} suffix="نفر" trend="زنده" sub="مشتریان سازمان" />
     </div>
     <div className="dashboard-grid">
      <section className="panel chart-panel"><div className="panel-head"><div><h3>فعالیت معاملات</h3><p>تعداد معاملات ثبت‌شده در هفت روز اخیر؛ بر اساس اطلاعات سرور</p></div></div>{dashboardData?.daily_activity?.length?<div className="daily-chart">{dashboardData.daily_activity.map((item,index)=>{const max=Math.max(1,...dashboardData.daily_activity.map(day=>day.count));const height=item.count?Math.max(8,item.count/max*100):3;return <div className="daily-chart-column" key={item.date}><strong>{item.count}</strong><div className="daily-chart-track"><i style={{height:height+"%"}}/></div><small>{new Date(item.date+"T12:00:00").toLocaleDateString("fa-AF",{weekday:"short"})}</small></div>;})}</div>:<div className="empty">هنوز داده‌ای برای نمودار ثبت نشده است.</div>}</section>
      <section className="panel rates-panel"><div className="panel-head"><div><h3>نرخ ارزها</h3><p>آخرین نرخ‌های ثبت‌شده در سرور</p></div><button className="text-btn" onClick={()=>setPage("rates")}>مشاهده همه ←</button></div><div className="rate-list">{liveRates.map(r=><div className="rate-row" key={r.c}><div className="currency-badge">{r.c.slice(0,1)}</div><div className="rate-name"><b>{r.c}</b><small>{r.n}</small></div><div className="rate-values"><b>{r.buy}</b><small>خرید / {r.sell} فروش</small></div><span className={r.change.includes("−")?"down":"up"}>{r.change}</span></div>)}</div><div className="rate-foot">{liveRates.length?"نرخ‌ها از دیتابیس سازمان دریافت شده‌اند.":"هنوز نرخی برای این سازمان ثبت نشده است."}</div></section>
     </div>
     <section className="panel transactions-panel"><div className="panel-head"><div><h3>آخرین معاملات</h3><p>معاملات واقعی ثبت‌شده در سرور</p></div><div className="table-tools"><input placeholder="جست‌وجوی مشتری یا شماره..." value={query} onChange={e=>setQuery(e.target.value)}/><button className="text-btn" onClick={()=>setPage("transactions")}>تمام معاملات ←</button></div></div><Deals rows={filtered}/></section>
    </>:<ModulePage page={page} query={query} setQuery={setQuery} notify={notify} organization={organization} branchId={selectedBranchId} refreshKey={refreshKey} onRefresh={()=>setRefreshKey(v=>v+1)} />}
    <footer>© ۱۴۰۵ NEXORA SARAFI <span>{dashboardData?"اطلاعات داشبورد از API دریافت شده است":"در انتظار اتصال به اطلاعات سازمان"}</span></footer>
   </div>
  </main>
  {showStaff&&<StaffAddModal organization={organization} onClose={()=>setShowStaff(false)} onCreated={()=>{setShowStaff(false);setRefreshKey(v=>v+1);notify("کارمند به سازمان اضافه شد.");}}/>}
  {showBranch&&<BranchCreateModal organization={organization} onClose={()=>setShowBranch(false)} onCreated={branch=>{setShowBranch(false);setOrganization(current=>current?{...current,branches:[...(current.branches||[]),branch]}:current);setOrganizations(list=>list.map(item=>item.id===organization.id?{...item,branches:[...(item.branches||[]),branch]}:item));setRefreshKey(v=>v+1);notify("شعبه جدید ایجاد شد.");}}/>}
  {showCashbox&&<CashboxCreateModal organization={organization} onClose={()=>setShowCashbox(false)} onCreated={()=>{setShowCashbox(false);setRefreshKey(v=>v+1);notify("صندوق و موجودی افتتاحیه ثبت شد.");}}/>}
  {showRate&&<RateCreateModal organization={organization} onClose={()=>setShowRate(false)} onCreated={()=>{setShowRate(false);setRefreshKey(v=>v+1);notify("نرخ ارز ثبت شد.");}}/>}
  {showCustomer&&<CustomerCreateModal organization={organization} onClose={()=>setShowCustomer(false)} onCreated={()=>{setShowCustomer(false);setRefreshKey(v=>v+1);notify("مشتری با موفقیت ثبت شد.");}}/>}
  {showDeal&&<TransactionCreateModal organization={organization} preferredBranchId={selectedBranchId} onClose={()=>setShowDeal(false)} onCreated={()=>{setShowDeal(false);setRefreshKey(v=>v+1);notify("معامله به‌صورت پیش‌نویس در دیتابیس ثبت شد.");}}/>}
  {toast&&<div className="toast">✓ {toast}</div>}
 </div>
}

const moduleRows = {
 transactions:{desc:"فهرست معاملات خرید، فروش و تبدیل ارز",search:"جست‌وجوی شماره معامله یا مشتری",headers:["شماره","مشتری","نوع معامله","مقدار","مقدار دریافتی","زمان","وضعیت"],rows:[]},
 customers:{desc:"مدیریت مشخصات و سوابق مشتریان صرافی",search:"جست‌وجوی نام یا شماره تماس",headers:["کد مشتری","نام مشتری","شماره تماس","شناسه","تاریخ ثبت","وضعیت","عملیات"],rows:[]},
 rates:{desc:"مدیریت نرخ خرید و فروش ارزها",search:"جست‌وجوی کد یا نام ارز",headers:["جفت ارز","نام","نرخ خرید","نرخ فروش","زمان اعتبار","وضعیت"],rows:[]},
 cash:{desc:"نمای کلی صندوق‌ها و موجودی به تفکیک ارز",search:"جست‌وجوی صندوق یا شعبه",headers:["نام صندوق","شعبه","مسئول","ارز","موجودی","وضعیت"],rows:[]},
 "cash-counts":{desc:"ثبت شمارش فزیکی پول، مقایسه با دفترکل و تأیید مستقل مدیر",search:"جست‌وجوی شماره شمارش یا صندوق",headers:["شماره شمارش","صندوق","شعبه","موجودی دفتری","موجودی شمارش‌شده","اختلاف","ثبت‌کننده","تأییدکننده","وضعیت","عملیات"],rows:[]},
 "cash-shifts":{desc:"بازکردن شیفت صندوق‌دار، ثبت موجودی ختم شیفت و تأیید مستقل مدیر",search:"جست‌وجوی شماره شیفت یا صندوق",headers:["شماره شیفت","صندوق","شعبه","موجودی آغاز","موجودی دفتری ختم","شمارش‌شده","اختلاف","صندوق‌دار","تأییدکننده","وضعیت","عملیات"],rows:[]},
 "cash-vouchers":{desc:"ثبت مصارف و عواید نقدی با تأیید مستقل و سند حسابداری خودکار",search:"جست‌وجوی شماره سند یا شرح",headers:["شماره سند","نوع","دسته‌بندی","شرح","صندوق","شعبه","مقدار","ارز","ثبت‌کننده","تأییدکننده","وضعیت","عملیات"],rows:[]},
 accounting:{desc:"نمای کلی مانده حساب‌ها بر اساس دفترکل",search:"جست‌وجوی کد حساب",headers:["کد حساب","ارز","بدهکار","بستانکار","مانده بدهکار","وضعیت"],rows:[]},
 journals:{desc:"دفتر اسناد ثبت‌شده با ریز ثبت‌های بدهکار و بستانکار",search:"جست‌وجوی شماره سند یا حساب",headers:["شماره سند","شعبه","شرح","ثبت‌های مالی","زمان ثبت","ثبت‌کننده","وضعیت"],rows:[]},
 reports:{desc:"گزارش‌های مدیریتی و مالی صرافی",search:"جست‌وجوی گزارش",headers:["نوع","وضعیت","جفت ارز","تعداد","مجموع خروجی","مجموع دریافتی"],rows:[]},
 branches:{desc:"مدیریت شعب مستقل در هر سازمان صرافی",search:"جست‌وجوی نام یا کد شعبه",headers:["کد شعبه","نام شعبه","نشانی","تلفن","—","وضعیت"],rows:[]},
 staff:{desc:"مدیریت کاربران، نقش‌ها و سطح دسترسی",search:"جست‌وجوی نام کارمند",headers:["نام کارمند","نام کاربری","نقش‌ها","شعبه‌های مجاز","تاریخ عضویت","وضعیت","دسترسی"],rows:[]},
 audit:{desc:"تاریخچه تغییرات و رویدادهای ثبت‌شده در سازمان",search:"جست‌وجوی اقدام یا کاربر",headers:["شماره","اقدام","نوع موجودیت","شناسه","کاربر","زمان","سلامت زنجیره"],rows:[]},
 remittances:{desc:"ثبت، تأیید و پرداخت حواله‌های بین شعب",search:"جست‌وجوی شماره حواله یا گیرنده",headers:["شماره حواله","فرستنده","گیرنده","مقصد","نماینده","مقدار","ارز","وضعیت","عملیات"],rows:[]},
 agents:{desc:"مدیریت نمایندگان و همکاران پرداخت در شعب",search:"جست‌وجوی کد یا نام نماینده",headers:["کد نماینده","نام نماینده","شعبه","شماره تماس","وضعیت"],rows:[]},
 "agent-settlements":{desc:"تسویه بدهی‌های ثبت‌شده با نمایندگان از طریق دفترکل",search:"جست‌وجوی شماره تسویه یا نماینده",headers:["شماره تسویه","نماینده","شعبه","مقدار","ارز","وضعیت","عملیات"],rows:[]},
 banking:{desc:"مدیریت حساب‌های بانکی، مانده دفترکل و انتقال وجه میان بانک و صندوق",search:"جست‌وجوی بانک یا حساب",headers:["کد حساب","بانک","نام حساب","شماره حساب","شعبه","ارز","مانده","وضعیت"],rows:[]},
 "bank-reconciliation":{desc:"مقایسه مانده صورت‌حساب بانکی با دفترکل و تأیید مستقل تطبیق",search:"جست‌وجوی بانک یا تاریخ صورت‌حساب",headers:["بانک","حساب","تاریخ صورت‌حساب","مانده دفتری","مانده بانک","اختلاف","ثبت‌کننده","تأییدکننده","وضعیت","عملیات"],rows:[]},
 "bank-reconciliation":{desc:"مقایسه مانده صورت‌حساب بانکی با دفترکل و تأیید مستقل تطبیق",search:"جست‌وجوی بانک یا تاریخ",headers:["بانک","حساب","شعبه","تاریخ صورت‌حساب","مانده دفترکل","مانده بانک","اختلاف","ثبت‌کننده","تأییدکننده","وضعیت","عملیات"],rows:[]},
 settings:{desc:"تنظیمات عمومی سازمان و ترجیحات سیستم",search:"",headers:["تنظیم","مقدار فعلی","توضیح"],rows:[]}
};
function ModulePage({page,query,setQuery,notify,organization,branchId,refreshKey,onRefresh}){
 const data=moduleRows[page]||moduleRows.transactions;
 const [filter,setFilter]=useState("همه");
 const [fromDate,setFromDate]=useState("");
 const [toDate,setToDate]=useState("");
 const [remote,setRemote]=useState(null);
 const [loading,setLoading]=useState(false);
 const [error,setError]=useState("");
 const [accessTarget,setAccessTarget]=useState(null);
 const [customerTarget,setCustomerTarget]=useState(null);
 const [showRoleCreate,setShowRoleCreate]=useState(false);
 const [showCustomerCreate,setShowCustomerCreate]=useState(false);
 const [showCashboxTransfer,setShowCashboxTransfer]=useState(false);
 const [showBankAccountCreate,setShowBankAccountCreate]=useState(false);
 const [showBankTransfer,setShowBankTransfer]=useState(false);
 const [showBankReconciliationCreate,setShowBankReconciliationCreate]=useState(false);
 const [showBankReconciliation,setShowBankReconciliation]=useState(false);\n const [showCashVoucher,setShowCashVoucher]=useState(false);
 const [showCashCount,setShowCashCount]=useState(false);
 const [shiftModal,setShiftModal]=useState(null);
 const [showRemittanceCreate,setShowRemittanceCreate]=useState(false);
 const [showAgentCreate,setShowAgentCreate]=useState(false);
 const [showSettlementCreate,setShowSettlementCreate]=useState(false);
 const [journalPage,setJournalPage]=useState(1);
 const [journalPagination,setJournalPagination]=useState({page:1,has_more:false,total:0});
 const [auditCursor,setAuditCursor]=useState(null);
 const [auditHasMore,setAuditHasMore]=useState(false);
 const [auditLoadingMore,setAuditLoadingMore]=useState(false);
 React.useEffect(()=>{
  if(!organization?.id||page==="settings"){setRemote(null);return;}
  let active=true;
  setRemote({headers:data.headers,rows:[]});setLoading(true);setError("");
  if(page==="audit"){setAuditCursor(null);setAuditHasMore(false);}
  const base=`/api/organizations/${organization.id}`;
  const branchQuery=branchId?`?branch_id=${encodeURIComponent(branchId)}`:"";
  const get=async(path)=>{
   const response=await fetch(path,{credentials:"same-origin"});
   const result=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(result.detail||"دریافت اطلاعات ناموفق بود.");
   return result;
  };
  const date=(value)=>value?new Date(value).toLocaleDateString("fa-AF"):"—";
  const status=(value)=>value==="active"?"فعال":value==="posted"?"ثبت‌شده":value==="reversed"?"برگشت‌شده":value==="draft"?"پیش‌نویس":value==="suspended"?"تعلیق‌شده":value==="approved"?"تأییدشده":value==="pending"?"در انتظار تأیید":value==="pending_approval"?"در انتظار تأیید مدیر":value==="closed"?"بسته‌شده":value==="open"?"باز":value==="reconciled"?"تطبیق‌شده":value;
  (async()=>{
   try{
    let result;
    if(page==="transactions"){
     const data=await get(base+"/transactions/"+branchQuery);
     result={headers:["شماره","مشتری","نوع معامله","مقدار","مقدار دریافتی","تاریخ","وضعیت","عملیات"],rows:(data.transactions||[]).map(t=>{
      const row=[t.reference,t.customer_name||"مشتری بدون ثبت",t.kind==="buy"?"خرید":t.kind==="sell"?"فروش":"تبدیل",
       t.from_amount+" "+t.from_currency,t.to_amount+" "+t.to_currency,date(t.created_at),status(t.status)];
      row._id=t.id;row._status=t.status;return row;
     })};
    }else if(page==="customers"){
     const data=await get(base+"/customers/");
     result={headers:["کد مشتری","نام مشتری","شماره تماس","شناسه","تاریخ ثبت","وضعیت","عملیات"],rows:(data.customers||[]).map(c=>{
      const row=[c.customer_no,c.full_name,c.phone||"—",c.national_id||"—",date(c.created_at),status(c.status)];
      row._id=c.id;row._customer=c;return row;
     })};
    }else if(page==="rates"){
     const data=await get(base+"/rates/"+branchQuery);
     result={headers:["جفت ارز","نام","نرخ خرید","نرخ فروش","زمان اعتبار","وضعیت"],rows:(data.rates||[]).map(r=>[
      r.base_currency+" / "+r.quote_currency,"—",r.buy_rate,r.sell_rate,date(r.effective_at),"فعال"
     ])};
    }else if(page==="cash"){
     const [boxes,balanceData]=await Promise.all([get(base+"/cashboxes/"+branchQuery),get(base+"/cashboxes/balances/"+branchQuery)]);
     const balances=new Map((balanceData.cashboxes||[]).map(b=>[b.cashbox_id,b.balance]));
     result={headers:["نام صندوق","شعبه","مسئول","ارز","موجودی","وضعیت"],rows:(boxes.cashboxes||[]).map(b=>[
      b.name,b.branch_name||b.branch_id,"—",b.currency,balances.get(b.id)||"0",b.is_active?"فعال":"غیرفعال"
     ])};
    }else if(page==="banking"){
     const data=await get(base+"/banks/"+branchQuery);
     result={headers:["کد حساب","بانک","نام حساب","شماره حساب","شعبه","ارز","مانده","وضعیت"],rows:(data.bank_accounts||[]).map(b=>[b.code,b.bank_name,b.account_name,b.account_number_masked,b.branch,b.currency,b.balance,b.is_active?"فعال":"غیرفعال"])};
    }else if(page==="bank-reconciliation"){
     const data=await get(base+"/banks/reconciliations/"+branchQuery);
     result={headers:["بانک","حساب","شعبه","تاریخ صورت‌حساب","مانده دفترکل","مانده بانک","اختلاف","ثبت‌کننده","تأییدکننده","وضعیت","عملیات"],rows:(data.reconciliations||[]).map(item=>{const row=[item.bank_name,item.account_name,item.branch,date(item.statement_date),item.book_balance+" "+item.currency,item.statement_balance+" "+item.currency,item.difference+" "+item.currency,item.created_by,item.approved_by||"—",status(item.status)];row._id=item.id;row._status=item.status;return row;})};
    }else if(page==="bank-reconciliation"){
     const data=await get(base+"/banks/reconciliations/"+branchQuery);
     result={headers:moduleRows["bank-reconciliation"].headers,rows:(data.reconciliations||[]).map(item=>{
      const row=[item.bank_name,item.account_name,item.statement_date,item.book_balance+" "+item.currency,item.statement_balance+" "+item.currency,item.difference+" "+item.currency,item.created_by,item.approved_by||"—",item.status==="reconciled"?"تطبیق‌شده":(Number(item.difference)===0?"آماده تأیید":"دارای اختلاف")];
      row._id=item.id;row._status=item.status;return row;
     })};
    }else if(page==="cash-vouchers"){
     const data=await get(base+"/cash-vouchers/"+branchQuery);
     result={headers:moduleRows["cash-vouchers"].headers,rows:(data.vouchers||[]).map(item=>{
      const row=[item.reference,item.kind==="expense"?"مصرف":"عاید",item.category_code,item.description,item.cashbox,item.branch,item.amount,item.currency,item.created_by,item.approved_by||"—",status(item.status)];
      row._id=item.id;row._status=item.status;return row;
     })};
    }else if(page==="cash-counts"){
     const data=await get(base+"/cashboxes/counts/"+branchQuery);
     result={headers:["شماره شمارش","صندوق","شعبه","موجودی دفتری","موجودی شمارش‌شده","اختلاف","ثبت‌کننده","تأییدکننده","وضعیت","عملیات"],rows:(data.counts||[]).map(item=>{
      const row=[item.reference,item.cashbox,item.branch,item.book_balance+" "+item.currency,item.counted_balance+" "+item.currency,item.difference+" "+item.currency,item.counted_by,item.approved_by||"—",status(item.status)];
      row._id=item.id;row._status=item.status;return row;
     })};
    }else if(page==="cash-shifts"){
     const data=await get(base+"/cashboxes/shifts/"+branchQuery);
     result={headers:["شماره شیفت","صندوق","شعبه","موجودی آغاز","موجودی دفتری ختم","شمارش‌شده","اختلاف","صندوق‌دار","تأییدکننده","وضعیت","عملیات"],rows:(data.shifts||[]).map(item=>{
      const row=[item.reference,item.cashbox,item.branch,item.opening_balance+" "+item.currency,item.expected_closing_balance===null?"—":item.expected_closing_balance+" "+item.currency,item.counted_balance===null?"—":item.counted_balance+" "+item.currency,item.difference===null?"—":item.difference+" "+item.currency,item.opened_by,item.approved_by||"—",status(item.status)];
      row._id=item.id;row._status=item.status;return row;
     })};
    }else if(page==="accounting"){
     const data=await get(base+"/accounting/balances/"+branchQuery);
     result={headers:["کد حساب","ارز","بدهکار","بستانکار","مانده بدهکار","وضعیت"],rows:(data.balances||[]).map(b=>[
      b.account_code,b.currency,b.debit,b.credit,b.net_debit,"ثبت‌شده"
     ])};
    }else if(page==="journals"){
     const params=new URLSearchParams({page:String(journalPage),page_size:"50"});if(branchId)params.set("branch_id",branchId);if(fromDate)params.set("from_date",fromDate);if(toDate)params.set("to_date",toDate);
     const data=await get(base+"/accounting/journals/?"+params.toString());
     setJournalPagination(data.pagination||{page:journalPage,has_more:false,total:0});
     result={headers:["شماره سند","شعبه","شرح","ثبت‌های مالی","زمان ثبت","ثبت‌کننده","وضعیت"],rows:(data.journals||[]).map(j=>{
      const entries=j.entries.map(e=>e.account_code+" "+e.currency+" (بدهکار "+e.debit+" / بستانکار "+e.credit+")").join("؛ ");
      const row=[j.reference,j.branch,j.description||"—",entries||"—",date(j.created_at),j.created_by||"—","ثبت‌شده"];row._id=j.id;return row;
     })};
    }else if(page==="branches"){
     const data=await get(base+"/branches/");
     result={headers:["کد شعبه","نام شعبه","نشانی","تلفن","—","وضعیت"],rows:(data.branches||[]).map(b=>[
      b.code,b.name,b.address||"—",b.phone||"—","—",b.is_active?"فعال":"غیرفعال"
     ])};
    }else if(page==="staff"){
     const [data,roleData,branchData]=await Promise.all([
      get(base+"/members/"),get(base+"/roles/"),get(base+"/branches/")
     ]);
     const roleNames=new Map((roleData.roles||[]).map(role=>[role.id,role.name]));
     const branchNames=new Map((branchData.branches||[]).map(branch=>[branch.id,branch.name]));
     result={headers:["نام کارمند","نام کاربری","نقش‌ها","شعبه‌های مجاز","تاریخ عضویت","وضعیت","دسترسی"],rows:(data.members||[]).map(m=>{
      const row=[m.full_name||m.username,m.username,(m.role_ids||[]).map(id=>roleNames.get(id)||"نقش نامشخص").join("، ")||"بدون نقش",
       (m.branch_ids||[]).map(id=>branchNames.get(id)||"شعبه نامشخص").join("، ")||"بدون شعبه",date(m.created_at),status(m.status)];
      row._membershipId=m.membership_id;row._roleIds=m.role_ids||[];row._branchIds=m.branch_ids||[];row._status=m.status;row._isPrimaryAdmin=m.is_primary_admin;return row;
     })};
    }else if(page==="agents"){
     const data=await get(base+"/agents/");
     result={headers:["کد نماینده","نام نماینده","شعبه","شماره تماس","وضعیت"],rows:(data.agents||[]).map(a=>[a.code,a.name,a.branch_name,a.phone||"—",a.is_active?"فعال":"غیرفعال"])};
    }else if(page==="remittances"){
     const data=await get(base+"/remittances/"+branchQuery);
     result={headers:["شماره حواله","فرستنده","گیرنده","مقصد","نماینده","مقدار","ارز","وضعیت","عملیات"],rows:(data.remittances||[]).map(r=>{
      const state=r.status==="pending"?"در انتظار تأیید":r.status==="approved"?"تأییدشده":r.status==="paid"?"پرداخت‌شده":r.status==="cancelled"?"لغوشده":"پیش‌نویس";
      const row=[r.reference,r.sender_name,r.receiver_name,r.destination_branch,r.agent_name||"—",r.amount,r.currency,state];
      row._id=r.id;row._status=r.status;row._destinationBranchId=r.destination_branch_id;row._agentId=r.agent_id;return row;
     })};
    }else if(page==="agent-settlements"){
     const data=await get(base+"/agent-settlements/");
     result={headers:["شماره تسویه","نماینده","شعبه","مقدار","ارز","وضعیت","عملیات"],rows:(data.settlements||[]).map(item=>{const row=[item.reference,item.agent,item.branch,item.amount,item.currency,item.status==="posted"?"ثبت‌شده":"در انتظار تأیید"];row._id=item.id;row._status=item.status;return row;})};
    }else if(page==="audit"){
     const data=await get(base+"/audit-events/?limit=100"+(branchId?"&branch_id="+encodeURIComponent(branchId):""));
     setAuditCursor(data.pagination?.next_before_sequence??null);setAuditHasMore(Boolean(data.pagination?.has_more));
     result={headers:["شماره","اقدام","نوع موجودیت","شناسه","کاربر","زمان","سلامت زنجیره"],rows:(data.events||[]).map(event=>[
      String(event.sequence),event.action,event.entity_type,event.entity_id||"—",event.actor||"سیستم",date(event.created_at),data.integrity?.valid===false?"نیازمند بررسی":"تأییدشده"
     ])};
    }else if(page==="reports"){
     const reportParams=new URLSearchParams();if(branchId)reportParams.set("branch_id",branchId);if(fromDate)reportParams.set("from_date",fromDate);if(toDate)reportParams.set("to_date",toDate);
     const data=await get(base+"/reports/transactions/summary/"+(reportParams.toString()?"?"+reportParams.toString():""));
     result={headers:["نوع","وضعیت","جفت ارز","تعداد","مجموع خروجی","مجموع دریافتی"],rows:(data.summary||[]).map(r=>[
      r.kind,status(r.status),r.from_currency+" / "+r.to_currency,String(r.count),r.total_from,r.total_to
     ])};
    }
    if(active&&result)setRemote(result);
   }catch(err){if(active){setRemote({headers:data.headers,rows:[]});setError(err.message||"خطا در دریافت اطلاعات.");}}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[page,organization?.id,branchId,refreshKey,fromDate,toDate,journalPage]);
 async function memberStatusAction(row,newStatus){
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/members/${row._membershipId}/status/`,{
    method:"PATCH",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({status:newStatus})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"تغییر وضعیت کارمند انجام نشد.");
   notify(newStatus==="suspended"?"دسترسی کارمند تعلیق شد.":"دسترسی کارمند فعال شد.");
   onRefresh();
  }catch(err){notify(err.message||"خطا در تغییر وضعیت کارمند.");}
 }
 async function remittanceAction(row,action){
  try{
   let payload={action};
   if(action==="pay"){
    if(row._agentId){
     const mode=window.prompt("روش پرداخت را انتخاب کنید:\n1. پرداخت از صندوق شعبه\n2. پرداخت توسط نماینده","1");
     if(mode===null)return;
     if(mode==="2")payload.payout_method="agent";else if(mode!=="1")throw new Error("انتخاب روش پرداخت معتبر نیست.");
    }
    if(payload.payout_method!=="agent"){
    const response=await fetch(`/api/organizations/${organization.id}/cashboxes/`,{credentials:"same-origin"});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"دریافت صندوق‌ها ناموفق بود.");
    const choices=(data.cashboxes||[]).filter(box=>box.branch_id===row._destinationBranchId&&box.is_active);
    if(!choices.length)throw new Error("در شعبه مقصد صندوق فعال پیدا نشد.");
    const selected=window.prompt("شماره صندوق پرداخت را انتخاب کنید:\n"+choices.map((box,index)=>(index+1)+". "+box.name+" ("+box.currency+")").join("\n"));
    if(selected===null)return;
    const index=Number(selected)-1;
    if(!Number.isInteger(index)||!choices[index])throw new Error("انتخاب صندوق معتبر نیست.");
    payload.payout_cashbox_id=choices[index].id;
    }
   }
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/remittances/${row._id}/action/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify(payload)});
   const result=await response.json().catch(()=>({}));if(!response.ok)throw new Error(result.detail||"عملیات حواله انجام نشد.");
   notify(action==="approve"?"حواله تأیید و در دفتر مالی ثبت شد.":"پرداخت حواله در دفتر مالی ثبت شد.");onRefresh();
  }catch(err){notify(err.message||"خطا در عملیات حواله.");}
 }


 async function cashShiftAction(row){
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/cashboxes/shifts/${row._id}/action/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({action:"approve"})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"تأیید ختم شیفت انجام نشد.");
   notify(data.journal_id?"شیفت بسته و اختلاف در دفترکل ثبت شد.":"شیفت بدون اختلاف بسته شد.");onRefresh();
  }catch(err){notify(err.message||"خطا در تأیید ختم شیفت.");}
 }
 async function cashVoucherAction(row){
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/cash-vouchers/${row._id}/action/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({action:"approve"})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"تأیید سند مصرف/عاید انجام نشد.");
   notify("سند تأیید و در دفترکل ثبت شد.");onRefresh();
  }catch(err){notify(err.message||"خطا در تأیید سند.");}
 }
 async function bankReconciliationAction(row){
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/banks/reconciliations/${row._id}/action/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({action:"approve"})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"تأیید تطبیق انجام نشد.");
   notify("تطبیق بانکی تأیید شد.");onRefresh();
  }catch(err){notify(err.message||"خطا در تأیید تطبیق بانکی.");}
 }
 async function cashCountAction(row){
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/cashboxes/counts/${row._id}/action/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({action:"approve"})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"تأیید شمارش انجام نشد.");
   notify(data.journal_id?"شمارش تأیید و اختلاف در دفترکل ثبت شد.":"شمارش بدون اختلاف تأیید شد.");onRefresh();
  }catch(err){notify(err.message||"خطا در تأیید شمارش.");}
 }
 async function agentSettlementAction(row){
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/agent-settlements/${row._id}/action/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({action:"approve"})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"تأیید تسویه انجام نشد.");
   notify("تسویه نماینده در دفتر مالی ثبت شد.");onRefresh();
  }catch(err){notify(err.message||"خطا در ثبت تسویه.");}
 }
 async function loadMoreAudit(){
  if(!auditCursor||auditLoadingMore)return;
  setAuditLoadingMore(true);
  try{
   const params=new URLSearchParams({limit:"100",before_sequence:String(auditCursor)});
   if(branchId)params.set("branch_id",branchId);
   const response=await fetch(`/api/organizations/${organization.id}/audit-events/?${params.toString()}`,{credentials:"same-origin"});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"دریافت ادامه رویدادها ناموفق بود.");
   const date=value=>value?new Date(value).toLocaleDateString("fa-AF"):"—";
   const extra=(data.events||[]).map(event=>[
    String(event.sequence),event.action,event.entity_type,event.entity_id||"—",event.actor||"سیستم",date(event.created_at),data.integrity?.valid===false?"نیازمند بررسی":"تأییدشده"
   ]);
   setRemote(current=>current?{...current,rows:[...current.rows,...extra]}:current);
   setAuditCursor(data.pagination?.next_before_sequence??null);
   setAuditHasMore(Boolean(data.pagination?.has_more));
  }catch(err){notify(err.message||"خطا در دریافت رویدادها.");}
  finally{setAuditLoadingMore(false);}
 }
 function exportCurrentRows(){
  const csvCell=(value)=>{
   let text=String(value??"");
   if(/^[=+@-]/.test(text))text="'"+text;
   return '"'+text.replace(/"/g,'""')+'"';
  };
  const lines=[headers.map(csvCell).join(","),...rows.map(row=>row.map(csvCell).join(","))];
  const blob=new Blob(["\uFEFF"+lines.join("\r\n")],{type:"text/csv;charset=utf-8;"});
  const url=URL.createObjectURL(blob);
  const link=document.createElement("a");
  link.href=url;
  link.download="nexora-"+page+"-"+new Date().toISOString().slice(0,10)+".csv";
  document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);
 }
 async function transactionAction(row,action){
  try{
   let reason="";
   if(action==="reverse"){reason=window.prompt("دلیل برگشت معامله را وارد کنید:")||"";if(!reason.trim())return;}
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/transactions/${row._id}/action/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify(action==="post"?{action}:{action,reason})
   });
   const result=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(result.detail||"عملیات انجام نشد.");
   notify(action==="post"?"معامله در دفتر مالی ثبت شد.":"معامله با سند معکوس برگشت داده شد.");
   onRefresh();
  }catch(err){notify(err.message||"خطا در عملیات معامله.");}
 }
 const activeRows=remote?.rows??[];
 const headers=remote?.headers??data.headers;
 const rows=activeRows.filter(row=>row.join(" ").toLowerCase().includes(query.toLowerCase())).filter(row=>filter==="همه"||row[row.length-1]===filter);
 const icon=nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[1]||"▦";
 return <div className="module-content">
  <div className="module-intro"><div className="module-icon">{icon}</div><div><h2>{nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[2]}</h2><p>{data.desc}</p></div></div>
  <div className="stats module-stats"><Stat icon="▤" label="تعداد موارد" value={String(activeRows.length).padStart(2,"0")} suffix="مورد" trend={loading?"در حال دریافت":remote?"زنده":"—"} sub={remote?"دریافت‌شده از API":"هنوز داده‌ای برای نمایش موجود نیست"}/><Stat icon="◷" label="وضعیت اتصال" value={loading?"…":remote?"API":"—"} suffix="" trend={error?"خطا":remote?"متصل":"بدون اتصال"} sub={error||"فقط اطلاعات دریافت‌شده از سرور نمایش داده می‌شود"}/><Stat icon="⌂" label="دامنه اطلاعات" value="سازمانی" suffix="" trend="چندشعبه‌ای" sub="با جداسازی دسترسی شعبه‌ها"/></div>
  <section className="panel"><div className="panel-head"><div><h3>فهرست {nav.flatMap(g=>g.items).find(i=>i[0]===page)?.[2]}</h3><p>{loading?"در حال دریافت اطلاعات از سرور…":error|| (remote?"اطلاعات واقعی از پایگاه داده سازمان":"این بخش هنوز به API وصل نشده است؛ داده نمونه نمایش داده نمی‌شود.")}</p></div><div className="table-tools">{(page==="reports"||page==="journals")&&<><input aria-label="از تاریخ" type="date" value={fromDate} onChange={e=>{setFromDate(e.target.value);setJournalPage(1);}}/><input aria-label="تا تاریخ" type="date" value={toDate} onChange={e=>{setToDate(e.target.value);setJournalPage(1);}}/></> }{data.search&&<input placeholder={data.search} value={query} onChange={e=>setQuery(e.target.value)}/>}{page==="cash"&&<button className="table-action" onClick={()=>setShowCashboxTransfer(true)}>انتقال داخلی وجه</button>}{page==="banking"&&<button className="table-action" onClick={()=>setShowBankTransfer(true)}>انتقال بانک و صندوق</button>}{page==="bank-reconciliation"&&<button className="table-action" onClick={()=>setShowBankReconciliationCreate(true)}>ثبت صورت‌حساب جدید</button>}{page==="bank-reconciliation"&&<button className="table-action" onClick={()=>setShowBankReconciliation(true)}>ثبت صورت‌حساب جدید</button>}{page==="cash-counts"&&<button className="table-action" onClick={()=>setShowCashCount(true)}>ثبت شمارش جدید</button>}{page==="cash-shifts"&&<button className="table-action" onClick={()=>setShiftModal({mode:"open"})}>بازکردن شیفت جدید</button>}{page==="customers"&&<button className="table-action" onClick={()=>setShowCustomerCreate(true)}>ثبت مشتری جدید</button>}{page==="staff"&&<button className="table-action" onClick={()=>setShowRoleCreate(true)}>ایجاد نقش جدید</button>}{page==="remittances"&&<button className="table-action" onClick={()=>setShowRemittanceCreate(true)}>ثبت حواله جدید</button>}{page==="agents"&&<button className="table-action" onClick={()=>setShowAgentCreate(true)}>ثبت نماینده جدید</button>}{page==="agent-settlements"&&<button className="table-action" onClick={()=>setShowSettlementCreate(true)}>ثبت تسویه جدید</button>}<select value={filter} onChange={e=>setFilter(e.target.value)}><option>همه</option><option>فعال</option><option>ثبت‌شده</option><option>پیش‌نویس</option><option>تعلیق‌شده</option><option>برگشت‌شده</option><option>تطبیق‌شده</option></select></div></div>
  <div className="table-wrap"><table><thead><tr>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map((row,i)=><tr key={row._id||i}>{row.map((v,j)=><td key={j}>{j===row.length-1?<span className={["فعال","ثبت‌شده","متوازن","تطبیق‌شده"].includes(v)?"pill done":"pill pending"}>{v}</span>:<b className={j===0?"mono":""}>{v}</b>}</td>)}{page==="transactions"&&<td>{row._status==="draft"?<button className="table-action" onClick={()=>transactionAction(row,"post")}>ثبت نهایی</button>:row._status==="posted"?<button className="table-action danger" onClick={()=>transactionAction(row,"reverse")}>برگشت</button>:<span>—</span>}</td>}{page==="customers"&&<td><button className="table-action" onClick={()=>setCustomerTarget(row._customer)}>ویرایش</button></td>}{page==="staff"&&<td>{!row._isPrimaryAdmin&&row._status==="active"&&<button className="table-action" onClick={()=>setAccessTarget({id:row._membershipId,roleIds:row._roleIds,branchIds:row._branchIds})}>مدیریت دسترسی</button>}{!row._isPrimaryAdmin&&<button className={row._status==="active"?"table-action danger":"table-action"} onClick={()=>memberStatusAction(row,row._status==="active"?"suspended":"active")}>{row._status==="active"?"تعلیق":"فعال‌سازی"}</button>}</td>}{page==="remittances"&&<td>{row._status==="pending"?<button className="table-action" onClick={()=>remittanceAction(row,"approve")}>تأیید حواله</button>:row._status==="approved"?<button className="table-action" onClick={()=>remittanceAction(row,"pay")}>پرداخت حواله</button>:<span>—</span>}</td>}{page==="agent-settlements"&&<td>{row._status==="pending"?<button className="table-action" onClick={()=>agentSettlementAction(row)}>تأیید و ثبت</button>:<span>—</span>}</td>}{page==="cash-vouchers"&&<td>{row._status==="pending"?<button className="table-action" onClick={()=>cashVoucherAction(row)}>تأیید و ثبت</button>:<span>—</span>}</td>}{page==="bank-reconciliation"&&<td>{row._status==="pending"&&Number(row[6].split(" ")[0])===0?<button className="table-action" onClick={()=>bankReconciliationAction(row)}>تأیید تطبیق</button>:<span>—</span>}</td>}{page==="bank-reconciliation"&&<td>{row._status==="pending"&&row[8]==="آماده تأیید"?<button className="table-action" onClick={()=>bankReconciliationAction(row)}>تأیید تطبیق</button>:<span>—</span>}</td>}{page==="cash-counts"&&<td>{row._status==="pending"?<button className="table-action" onClick={()=>cashCountAction(row)}>تأیید شمارش</button>:<span>—</span>}</td>}{page==="cash-shifts"&&<td>{row._status==="open"?<button className="table-action" onClick={()=>setShiftModal({mode:"close",shift:row})}>ثبت ختم شیفت</button>:row._status==="pending_approval"?<button className="table-action" onClick={()=>cashShiftAction(row)}>تأیید ختم شیفت</button>:<span>—</span>}</td>}</tr>)}</tbody></table>{!rows.length&&<div className="empty">{loading?"در حال دریافت…":"موردی با این مشخصات پیدا نشد."}</div>}</div>
  {page==="journals"&&<div className="table-footer"><span>مجموع اسناد: {journalPagination.total||0} · صفحه {journalPagination.page||journalPage}</span><button className="table-action" onClick={()=>setJournalPage(p=>Math.max(1,p-1))} disabled={journalPage<=1||loading}>قبلی</button><button className="table-action" onClick={()=>setJournalPage(p=>p+1)} disabled={!journalPagination.has_more||loading}>بعدی</button></div>}
  {page==="audit"&&auditHasMore&&<div className="table-footer"><button className="table-action" onClick={loadMoreAudit} disabled={auditLoadingMore}>{auditLoadingMore?"در حال دریافت…":"بارگذاری رویدادهای بیشتر"}</button></div>}
  <div className="module-note">{error?"دریافت اطلاعات با خطا روبه‌رو شد.":remote?"این اطلاعات از API دریافت شده و بر اساس دسترسی سازمان و شعبه محدود شده است.":"این بخش هنوز به API کامل متصل نشده است."}</div></section>
  {customerTarget&&<CustomerEditModal organization={organization} customer={customerTarget} onClose={()=>setCustomerTarget(null)} onSaved={()=>{setCustomerTarget(null);onRefresh();notify("پرونده مشتری به‌روزرسانی شد.");}}/>}
  {accessTarget&&<StaffAccessModal organization={organization} target={accessTarget} onClose={()=>setAccessTarget(null)} onSaved={()=>{setAccessTarget(null);onRefresh();notify("دسترسی‌های کارمند به‌روزرسانی شد.");}}/>}
  {showCashVoucher&&<CashVoucherCreateModal organization={organization} onClose={()=>setShowCashVoucher(false)} onCreated={()=>{setShowCashVoucher(false);onRefresh();notify("سند مصرف/عاید ثبت شد و برای تأیید ارسال گردید.");}}/>}{showBankAccountCreate&&<BankAccountCreateModal organization={organization} onClose={()=>setShowBankAccountCreate(false)} onCreated={()=>{setShowBankAccountCreate(false);onRefresh();notify("حساب بانکی ثبت شد.");}}/>}
  {showBankReconciliation&&<BankReconciliationCreateModal organization={organization} onClose={()=>setShowBankReconciliation(false)} onCreated={()=>{setShowBankReconciliation(false);onRefresh();notify("صورت‌حساب برای تطبیق ثبت شد.");}}/>}
  {showBankTransfer&&<BankTransferModal organization={organization} onClose={()=>setShowBankTransfer(false)} onCreated={()=>{setShowBankTransfer(false);onRefresh();notify("انتقال وجه در دفترکل ثبت شد.");}}/>}{showBankReconciliationCreate&&<BankReconciliationCreateModal organization={organization} onClose={()=>setShowBankReconciliationCreate(false)} onCreated={()=>{setShowBankReconciliationCreate(false);onRefresh();notify("صورت‌حساب ثبت شد؛ تأیید فقط پس از تطبیق کامل ممکن است.");}}/>}
  {showCashboxTransfer&&<CashboxTransferModal organization={organization} onClose={()=>setShowCashboxTransfer(false)} onCreated={()=>{setShowCashboxTransfer(false);onRefresh();notify("انتقال داخلی در دفتر مالی ثبت شد.");}}/>}{showCashCount&&<CashCountCreateModal organization={organization} onClose={()=>setShowCashCount(false)} onCreated={()=>{setShowCashCount(false);onRefresh();notify("شمارش ثبت شد؛ برای ثبت اختلاف، تأیید مدیر لازم است.");}}/>}{shiftModal&&<CashboxShiftModal organization={organization} mode={shiftModal.mode} shift={shiftModal.shift} onClose={()=>setShiftModal(null)} onCreated={()=>{setShiftModal(null);onRefresh();notify(shiftModal.mode==="open"?"شیفت صندوق باز شد. ختم شیفت پس از شمارش و تأیید مدیر نهایی می‌شود.":"ختم شیفت برای تأیید مدیر ارسال شد.");}}/>}
  {showCustomerCreate&&<CustomerCreateModal organization={organization} onClose={()=>setShowCustomerCreate(false)} onCreated={()=>{setShowCustomerCreate(false);onRefresh();notify("مشتری جدید ثبت شد.");}}/>}
  {showRoleCreate&&<RoleCreateModal organization={organization} onClose={()=>setShowRoleCreate(false)} onCreated={()=>{setShowRoleCreate(false);onRefresh();notify("نقش جدید ایجاد شد.");}}/>}
  {showRemittanceCreate&&<RemittanceCreateModal organization={organization} onClose={()=>setShowRemittanceCreate(false)} onCreated={()=>{setShowRemittanceCreate(false);onRefresh();notify("حواله در انتظار تأیید ثبت شد.");}}/>}
  {showAgentCreate&&<AgentCreateModal organization={organization} onClose={()=>setShowAgentCreate(false)} onCreated={()=>{setShowAgentCreate(false);onRefresh();notify("نماینده جدید ثبت شد.");}}/>}
  {showSettlementCreate&&<AgentSettlementCreateModal organization={organization} onClose={()=>setShowSettlementCreate(false)} onCreated={()=>{setShowSettlementCreate(false);onRefresh();notify("درخواست تسویه برای تأیید ثبت شد.");}}/>}
  <div className="module-shortcuts"><button className="btn secondary" onClick={exportCurrentRows} disabled={loading||!!error||!rows.length}>دریافت خروجی CSV</button></div>
 </div>
}


















function AgentSettlementCreateModal({organization,onClose,onCreated}){
 const [agents,setAgents]=useState([]);
 const [cashboxes,setCashboxes]=useState([]);
 const [branches,setBranches]=useState([]);
 const [agentId,setAgentId]=useState("");
 const [cashboxId,setCashboxId]=useState("");
 const [reference,setReference]=useState("");
 const [amount,setAmount]=useState("");
 const [note,setNote]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;const base=`/api/organizations/${organization.id}`;
  Promise.all([fetch(base+"/agents/"),fetch(base+"/cashboxes/"),fetch(base+"/branches/")])
   .then(async responses=>{const values=await Promise.all(responses.map(r=>r.json().catch(()=>({}))));if(responses.some(r=>!r.ok))throw new Error(values.find(v=>v.detail)?.detail||"دریافت اطلاعات ناموفق بود.");return values;})
   .then(([a,c,b])=>{if(active){setAgents(a.agents||[]);setCashboxes(c.cashboxes||[]);setBranches(b.branches||[]);setAgentId(a.agents?.[0]?.id||"");}})
   .catch(err=>{if(active)setError(err.message||"خطا در دریافت اطلاعات.");})
   .finally(()=>{if(active)setLoading(false);});
  return ()=>{active=false;};
 },[organization?.id]);
 const agent=agents.find(a=>a.id===agentId);
 const boxes=cashboxes.filter(box=>box.branch_id===agent?.branch_id&&box.is_active);
 const selectedBox=boxes.find(box=>box.id===cashboxId);
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   if(!agent||!selectedBox)throw new Error("نماینده و صندوق هم‌ارز را انتخاب کنید.");
   const csrfResponse=await fetch("/api/auth/csrf/");const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/agent-settlements/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({reference,branch_id:agent.branch_id,agent_id:agent.id,currency:selectedBox.currency,amount,cashbox_id:selectedBox.id,note})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"ثبت تسویه ناموفق بود.");onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت تسویه.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت درخواست تسویه نماینده</h2><p>مبلغ از مانده بدهی ثبت‌شده به نماینده کسر می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت اطلاعات…</p>:<>
    <div className="form-grid"><div><label>شماره تسویه</label><input value={reference} onChange={e=>setReference(e.target.value)} required maxLength={50}/></div><div><label>نماینده</label><select value={agentId} onChange={e=>{setAgentId(e.target.value);setCashboxId("");}} required>{agents.filter(a=>a.is_active).map(a=><option key={a.id} value={a.id}>{a.name} · {a.code}</option>)}</select></div><div><label>صندوق پرداخت</label><select value={cashboxId} onChange={e=>setCashboxId(e.target.value)} required><option value="">انتخاب صندوق</option>{boxes.map(box=><option key={box.id} value={box.id}>{box.name} · {box.currency}</option>)}</select></div><div><label>مقدار تسویه</label><input type="number" min="0.00000001" step="any" value={amount} onChange={e=>setAmount(e.target.value)} required/></div></div>
    <label>یادداشت</label><input value={note} onChange={e=>setNote(e.target.value)} maxLength={250}/>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!agentId||!cashboxId||!reference.trim()||!amount}>{busy?"در حال ثبت…":"ثبت درخواست"}</button></div>
  </form>
 </div>;
}

function AgentCreateModal({organization,onClose,onCreated}){
 const [branches,setBranches]=useState([]);
 const [branchId,setBranchId]=useState("");
 const [code,setCode]=useState("");
 const [name,setName]=useState("");
 const [phone,setPhone]=useState("");
 const [address,setAddress]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  fetch(`/api/organizations/${organization.id}/branches/`,{credentials:"same-origin"})
   .then(async response=>{const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"دریافت شعبه‌ها ناموفق بود.");return data;})
   .then(data=>{if(active){setBranches(data.branches||[]);setBranchId(data.branches?.[0]?.id||"");}})
   .catch(err=>{if(active)setError(err.message||"خطا در دریافت شعبه‌ها.");})
   .finally(()=>{if(active)setLoading(false);});
  return ()=>{active=false;};
 },[organization?.id]);
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/agents/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({branch_id:branchId,code,name,phone,address})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"ثبت نماینده ناموفق بود.");onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت نماینده.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت نماینده جدید</h2><p>نماینده به یک شعبه از همین سازمان متصل می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت شعبه‌ها…</p>:<>
    <div className="form-grid"><div><label>کد نماینده</label><input value={code} onChange={event=>setCode(event.target.value)} maxLength={30} required/></div><div><label>نام نماینده</label><input value={name} onChange={event=>setName(event.target.value)} maxLength={180} required/></div><div><label>شعبه</label><select value={branchId} onChange={event=>setBranchId(event.target.value)} required>{branches.map(branch=><option key={branch.id} value={branch.id}>{branch.name}</option>)}</select></div><div><label>شماره تماس</label><input value={phone} onChange={event=>setPhone(event.target.value)} maxLength={40}/></div></div>
    <label>نشانی</label><input value={address} onChange={event=>setAddress(event.target.value)}/>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!branchId||!code.trim()||!name.trim()}>{busy?"در حال ثبت…":"ثبت نماینده"}</button></div>
  </form>
 </div>;
}

function RemittanceCreateModal({organization,onClose,onCreated}){
 const [branches,setBranches]=useState([]);
 const [cashboxes,setCashboxes]=useState([]);
 const [agents,setAgents]=useState([]);
 const [reference,setReference]=useState("");
 const [originId,setOriginId]=useState("");
 const [destinationId,setDestinationId]=useState("");
 const [sourceCashboxId,setSourceCashboxId]=useState("");
 const [agentId,setAgentId]=useState("");
 const [sender,setSender]=useState("");
 const [receiver,setReceiver]=useState("");
 const [phone,setPhone]=useState("");
 const [amount,setAmount]=useState("");
 const [note,setNote]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const base=`/api/organizations/${organization.id}`;
    const [branchResponse,cashResponse,agentResponse]=await Promise.all([
     fetch(base+"/branches/",{credentials:"same-origin"}),
     fetch(base+"/cashboxes/",{credentials:"same-origin"}),
     fetch(base+"/agents/",{credentials:"same-origin"})
    ]);
    const [branchData,cashData,agentData]=await Promise.all([branchResponse.json(),cashResponse.json(),agentResponse.json()]);
    if(!branchResponse.ok||!cashResponse.ok||!agentResponse.ok)throw new Error(branchData.detail||cashData.detail||agentData.detail||"دریافت اطلاعات اولیه حواله ناموفق بود.");
    if(active){
     const branchList=branchData.branches||[];
     const boxList=cashData.cashboxes||[];
     setBranches(branchList);setCashboxes(boxList);setAgents(agentData.agents||[]);
     setOriginId(branchList[0]?.id||"");setDestinationId(branchList[1]?.id||branchList[0]?.id||"");
     setSourceCashboxId(boxList.find(box=>box.branch_id===branchList[0]?.id)?.id||"");
    }
   }catch(err){if(active)setError(err.message||"خطا در دریافت اطلاعات.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 const source=cashboxes.find(box=>box.id===sourceCashboxId);
 const destinationAgents=agents.filter(agent=>agent.branch_id===destinationId&&agent.is_active);
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   if(!source)throw new Error("صندوق مبدأ را انتخاب کنید.");
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/remittances/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({
     reference,origin_branch_id:originId,destination_branch_id:destinationId,
     agent_id:agentId||null,sender_name:sender,receiver_name:receiver,
     receiver_phone:phone,currency:source.currency,amount,
     source_cashbox_id:sourceCashboxId,note
    })
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ثبت حواله ناموفق بود.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت حواله.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت حواله جدید</h2><p>حواله پس از ثبت در وضعیت انتظار تأیید قرار می‌گیرد.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت شعبه‌ها و صندوق‌ها…</p>:<>
    <div className="form-grid">
     <div><label>شماره حواله</label><input value={reference} onChange={event=>setReference(event.target.value)} maxLength={50} required/></div>
     <div><label>مقدار</label><input type="number" min="0.00000001" step="any" value={amount} onChange={event=>setAmount(event.target.value)} required/></div>
     <div><label>شعبه مبدأ</label><select value={originId} onChange={event=>{setOriginId(event.target.value);setSourceCashboxId(cashboxes.find(box=>box.branch_id===event.target.value)?.id||"");}} required>{branches.map(branch=><option key={branch.id} value={branch.id}>{branch.name}</option>)}</select></div>
     <div><label>شعبه مقصد</label><select value={destinationId} onChange={event=>{setDestinationId(event.target.value);setAgentId("");}} required>{branches.map(branch=><option key={branch.id} value={branch.id}>{branch.name}</option>)}</select></div>
     <div><label>صندوق دریافت وجه</label><select value={sourceCashboxId} onChange={event=>setSourceCashboxId(event.target.value)} required>{cashboxes.filter(box=>box.branch_id===originId&&box.is_active).map(box=><option key={box.id} value={box.id}>{box.name} · {box.currency}</option>)}</select></div>
     <div><label>نماینده مقصد (اختیاری)</label><select value={agentId} onChange={event=>setAgentId(event.target.value)}><option value="">بدون نماینده</option>{destinationAgents.map(agent=><option key={agent.id} value={agent.id}>{agent.name}</option>)}</select></div>
     <div><label>نام فرستنده</label><input value={sender} onChange={event=>setSender(event.target.value)} maxLength={180} required/></div>
     <div><label>نام گیرنده</label><input value={receiver} onChange={event=>setReceiver(event.target.value)} maxLength={180} required/></div>
     <div><label>شماره تماس گیرنده</label><input value={phone} onChange={event=>setPhone(event.target.value)} maxLength={40}/></div>
    </div>
    <label>یادداشت</label><input value={note} onChange={event=>setNote(event.target.value)} maxLength={250}/>
    <p className="module-note">ارز حواله از ارز صندوق مبدأ گرفته می‌شود. پرداخت فقط از صندوق هم‌ارز در شعبه مقصد انجام می‌شود.</p>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!sourceCashboxId||!reference.trim()||!sender.trim()||!receiver.trim()||!amount}>{busy?"در حال ثبت…":"ثبت حواله"}</button></div>
  </form>
 </div>;
}

function RoleCreateModal({organization,onClose,onCreated}){
 const [name,setName]=useState("");
 const [code,setCode]=useState("");
 const [catalog,setCatalog]=useState([]);
 const [permissions,setPermissions]=useState([]);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const response=await fetch("/api/me/permissions/?organization_id="+encodeURIComponent(organization.id),{credentials:"same-origin"});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"دریافت فهرست مجوزها ناموفق بود.");
    if(active)setCatalog(data.catalog||[]);
   }catch(err){if(active)setError(err.message||"خطا در دریافت مجوزها.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 function toggle(code){setPermissions(current=>current.includes(code)?current.filter(item=>item!==code):[...current,code]);}
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch("/api/organizations/"+organization.id+"/roles/",{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({name,code,permissions})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ایجاد نقش ناموفق بود.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ایجاد نقش.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ایجاد نقش اختصاصی</h2><p>برای کارمندان این سازمان، مجوزهای دقیق تعیین کنید.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   <div className="form-grid"><div><label>نام نقش</label><input value={name} onChange={event=>setName(event.target.value)} required maxLength={100}/></div><div><label>کد نقش (انگلیسی)</label><input value={code} onChange={event=>setCode(event.target.value)} required pattern="[a-zA-Z0-9-]+" maxLength={80} placeholder="senior-cashier"/></div></div>
   <h4>مجوزهای نقش</h4>
   <div className="staff-search-results">{loading?<p>در حال دریافت مجوزها…</p>:catalog.map(item=><label className="staff-check" key={item.code}><input type="checkbox" checked={permissions.includes(item.code)} onChange={()=>toggle(item.code)}/><span><b>{item.code}</b><small>{item.description}</small></span></label>)}</div>
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!name.trim()||!code.trim()}>{busy?"در حال ثبت…":"ایجاد نقش"}</button></div>
  </form>
 </div>;
}

function StaffAccessModal({organization,target,onClose,onSaved}){
 const [roles,setRoles]=useState([]);
 const [branches,setBranches]=useState([]);
 const [roleIds,setRoleIds]=useState(target.roleIds||[]);
 const [branchIds,setBranchIds]=useState(target.branchIds||[]);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const base=`/api/organizations/${organization.id}`;
    const [roleResponse,branchResponse]=await Promise.all([
     fetch(base+"/roles/",{credentials:"same-origin"}),fetch(base+"/branches/",{credentials:"same-origin"})
    ]);
    const [roleData,branchData]=await Promise.all([roleResponse.json(),branchResponse.json()]);
    if(!roleResponse.ok||!branchResponse.ok)throw new Error(roleData.detail||branchData.detail||"دریافت نقش‌ها و شعبه‌ها ناموفق بود.");
    if(active){setRoles(roleData.roles||[]);setBranches(branchData.branches||[]);}
   }catch(err){if(active)setError(err.message||"خطا در دریافت دسترسی‌ها.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 function toggle(list,setList,id){setList(current=>current.includes(id)?current.filter(value=>value!==id):[...current,id]);}
 async function save(){
  setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const headers={"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken};
   const base=`/api/organizations/${organization.id}/members/${target.id}`;
   const branchResponse=await fetch(base+"/branches/",{method:"PUT",credentials:"same-origin",headers,body:JSON.stringify({branch_ids:branchIds})});
   const branchResult=await branchResponse.json().catch(()=>({}));
   if(!branchResponse.ok)throw new Error(branchResult.detail||"ذخیره دسترسی شعبه‌ها ناموفق بود.");
   const add=roleIds.filter(id=>!target.roleIds.includes(id));
   const remove=target.roleIds.filter(id=>!roleIds.includes(id));
   for(const roleId of add){
    const response=await fetch(base+"/roles/",{method:"POST",credentials:"same-origin",headers,body:JSON.stringify({role_id:roleId})});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"اختصاص نقش ناموفق بود.");
   }
   for(const roleId of remove){
    const response=await fetch(base+"/roles/",{method:"DELETE",credentials:"same-origin",headers,body:JSON.stringify({role_id:roleId})});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"لغو نقش ناموفق بود.");
   }
   onSaved();
  }catch(err){setError(err.message||"ذخیره دسترسی‌ها ناموفق بود.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <div className="modal"><div className="modal-head"><div><h2>مدیریت دسترسی کارمند</h2><p>نقش‌ها و شعبه‌های مجاز را انتخاب کنید.</p></div><button className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت…</p>:<>
    <h4>نقش‌ها</h4><div className="staff-search-results">{roles.map(role=><label className="staff-check" key={role.id}><input type="checkbox" checked={roleIds.includes(role.id)} onChange={()=>toggle(roleIds,setRoleIds,role.id)}/><span><b>{role.name}</b><small>{role.code}</small></span></label>)}</div>
    <h4>دسترسی شعبه‌ها</h4><div className="staff-search-results">{branches.map(branch=><label className="staff-check" key={branch.id}><input type="checkbox" checked={branchIds.includes(branch.id)} onChange={()=>toggle(branchIds,setBranchIds,branch.id)}/><span><b>{branch.name}</b><small>{branch.code}</small></span></label>)}</div>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" onClick={save} disabled={busy||loading}>{busy?"در حال ذخیره…":"ذخیره دسترسی‌ها"}</button></div>
  </div>
 </div>;
}

function StaffAddModal({organization,onClose,onCreated}){
 const [query,setQuery]=useState("");
 const [users,setUsers]=useState([]);
 const [selected,setSelected]=useState(null);
 const [loading,setLoading]=useState(false);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 async function search(){
  if(query.trim().length<2){setError("حداقل دو حرف وارد کنید.");return;}
  setLoading(true);setError("");setSelected(null);
  try{
   const response=await fetch(`/api/organizations/${organization.id}/available-users/?q=${encodeURIComponent(query.trim())}`,{credentials:"same-origin"});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"جستجوی کاربران انجام نشد.");
   setUsers(data.users||[]);
  }catch(err){setError(err.message||"خطا در جستجو.");}
  finally{setLoading(false);}
 }
 async function add(){
  if(!selected)return;
  setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/members/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({user_id:selected.id})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"افزودن کارمند انجام نشد.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در افزودن کارمند.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <div className="modal">
   <div className="modal-head"><div><h2>افزودن کارمند</h2><p>یک حساب کاربری موجود را به این سازمان متصل کنید.</p></div><button className="icon-btn" onClick={onClose}>×</button></div>
   <label>جستجو با نام، نام کاربری یا ایمیل</label>
   <div className="form-grid"><div><input value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>e.key==="Enter"&&(e.preventDefault(),search())} placeholder="نام یا ایمیل کاربر"/></div><div><button className="btn secondary" onClick={search} disabled={loading}>{loading?"جستجو…":"جستجو"}</button></div></div>
   <div className="staff-search-results">{users.map(user=><button key={user.id} className={selected?.id===user.id?"staff-result selected":"staff-result"} onClick={()=>setSelected(user)}><b>{user.full_name||user.username}</b><small>{user.username} · {user.email||"بدون ایمیل"}</small></button>)}</div>
   {selected&&<p>انتخاب‌شده: <b>{selected.username}</b></p>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" onClick={add} disabled={busy||!selected}>{busy?"در حال افزودن…":"افزودن به سازمان"}</button></div>
  </div>
 </div>;
}

function BranchCreateModal({organization,onClose,onCreated}){
 const [name,setName]=useState("");
 const [code,setCode]=useState("");
 const [address,setAddress]=useState("");
 const [phone,setPhone]=useState("");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 async function submit(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/branches/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({name,code,address,phone})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ایجاد شعبه انجام نشد.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ایجاد شعبه.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ایجاد شعبه جدید</h2><p>شعبه به همین سازمان صرافی اضافه می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   <div className="form-grid"><div><label>نام شعبه</label><input value={name} onChange={e=>setName(e.target.value)} required/></div><div><label>کد شعبه</label><input value={code} onChange={e=>setCode(e.target.value)} required/></div></div>
   <label>نشانی</label><input value={address} onChange={e=>setAddress(e.target.value)}/>
   <label>شماره تماس</label><input value={phone} onChange={e=>setPhone(e.target.value)} maxLength={40}/>
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy}>{busy?"در حال ایجاد…":"ایجاد شعبه"}</button></div>
  </form>
 </div>;
}



function CashboxShiftModal({organization,mode,shift,onClose,onCreated}){
 const [cashboxes,setCashboxes]=useState([]);
 const [cashboxId,setCashboxId]=useState("");
 const [amount,setAmount]=useState("");
 const [note,setNote]=useState("");
 const [loading,setLoading]=useState(mode==="open");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  if(mode!=="open")return;
  let active=true;
  fetch(`/api/organizations/${organization.id}/cashboxes/`,{credentials:"same-origin"})
   .then(async response=>{const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"دریافت صندوق‌ها ناموفق بود.");return data;})
   .then(data=>{if(active){const items=(data.cashboxes||[]).filter(box=>box.is_active);setCashboxes(items);setCashboxId(items[0]?.id||"");}})
   .catch(err=>{if(active)setError(err.message||"خطا در دریافت صندوق‌ها.");})
   .finally(()=>{if(active)setLoading(false);});
  return ()=>{active=false;};
 },[organization?.id,mode]);
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const url=mode==="open"?`/api/organizations/${organization.id}/cashboxes/shifts/`:`/api/organizations/${organization.id}/cashboxes/shifts/${shift._id}/close/`;
   const payload=mode==="open"?{cashbox_id:cashboxId,note}:{counted_balance:amount,note};
   const response=await fetch(url,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify(payload)});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"عملیات شیفت انجام نشد.");onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت شیفت.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>{mode==="open"?"بازکردن شیفت صندوق‌دار":"ثبت شمارش ختم شیفت"}</h2><p>{mode==="open"?"موجودی دفتری صندوق هنگام آغاز شیفت ذخیره می‌شود.":"موجودی واقعی را وارد کنید؛ مدیر دیگر باید ختم شیفت را تأیید کند."}</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {mode==="open"?loading?<p>در حال دریافت صندوق‌ها…</p>:<><label>صندوق</label><select value={cashboxId} onChange={event=>setCashboxId(event.target.value)} required><option value="">انتخاب صندوق</option>{cashboxes.map(box=><option key={box.id} value={box.id}>{box.name} — {box.currency}</option>)}</select></>:<><label>موجودی شمارش‌شده ({shift?.[3]?.split(" ").slice(-1)[0]||"ارز صندوق"})</label><input type="number" min="0" step="any" value={amount} onChange={event=>setAmount(event.target.value)} required/></>}
   <label>یادداشت</label><input value={note} onChange={event=>setNote(event.target.value)} maxLength={250}/>
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||(mode==="open"&&!cashboxId)||(mode==="close"&&!amount.trim())}>{busy?"در حال ثبت…":mode==="open"?"بازکردن شیفت":"ارسال برای تأیید"}</button></div>
  </form>
 </div>;
}

function CashCountCreateModal({organization,onClose,onCreated}){
 const [cashboxes,setCashboxes]=useState([]);
 const [cashboxId,setCashboxId]=useState("");
 const [countedBalance,setCountedBalance]=useState("");
 const [note,setNote]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  fetch(`/api/organizations/${organization.id}/cashboxes/`,{credentials:"same-origin"})
   .then(async response=>{const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"دریافت صندوق‌ها ناموفق بود.");return data;})
   .then(data=>{if(active){const items=(data.cashboxes||[]).filter(box=>box.is_active);setCashboxes(items);setCashboxId(items[0]?.id||"");}})
   .catch(err=>{if(active)setError(err.message||"خطا در دریافت صندوق‌ها.");})
   .finally(()=>{if(active)setLoading(false);});
  return ()=>{active=false;};
 },[organization?.id]);
 const selected=cashboxes.find(box=>box.id===cashboxId);
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/cashboxes/counts/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({cashbox_id:cashboxId,counted_balance:countedBalance,note})});
   const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"ثبت شمارش انجام نشد.");onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت شمارش.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت شمارش فزیکی صندوق</h2><p>موجودی دفتری هنگام ثبت به‌عنوان مبنا ذخیره می‌شود. تأیید باید توسط کاربر دیگری انجام شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت صندوق‌ها…</p>:<>
    <label>صندوق</label><select value={cashboxId} onChange={event=>setCashboxId(event.target.value)} required><option value="">انتخاب صندوق</option>{cashboxes.map(box=><option key={box.id} value={box.id}>{box.name} — {box.currency}</option>)}</select>
    <label>مقدار شمارش‌شده ({selected?.currency||"ارز"})</label><input type="number" min="0" step="any" value={countedBalance} onChange={event=>setCountedBalance(event.target.value)} required/>
    <label>یادداشت</label><input value={note} onChange={event=>setNote(event.target.value)} maxLength={250}/>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!cashboxId||!countedBalance.trim()}>{busy?"در حال ثبت…":"ثبت شمارش"}</button></div>
  </form>
 </div>;
}

function CashboxTransferModal({organization,onClose,onCreated}){
 const [cashboxes,setCashboxes]=useState([]);
 const [fromId,setFromId]=useState("");
 const [toId,setToId]=useState("");
 const [amount,setAmount]=useState("");
 const [description,setDescription]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const response=await fetch(`/api/organizations/${organization.id}/cashboxes/`,{credentials:"same-origin"});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||"دریافت صندوق‌ها ناموفق بود.");
    if(active){
     const available=(data.cashboxes||[]).filter(box=>box.is_active);
     setCashboxes(available);setFromId(available[0]?.id||"");
     const first=available[0];
     setToId(available.find(box=>box.id!==first?.id&&box.branch_id===first?.branch_id&&box.currency===first?.currency)?.id||"");
    }
   }catch(err){if(active)setError(err.message||"خطا در دریافت صندوق‌ها.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 const source=cashboxes.find(box=>box.id===fromId);
 const destinations=cashboxes.filter(box=>box.id!==fromId&&box.branch_id===source?.branch_id&&box.currency===source?.currency);
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/cashboxes/internal-transfer/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({from_cashbox_id:fromId,to_cashbox_id:toId,amount,description})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"انتقال وجه انجام نشد.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در انتقال وجه.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>انتقال داخلی بین صندوق‌ها</h2><p>انتقال فقط در یک شعبه و میان صندوق‌های هم‌ارز انجام می‌شود؛ سند حسابداری به‌صورت خودکار ثبت خواهد شد.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت صندوق‌ها…</p>:<>
    <label>صندوق مبدأ</label><select value={fromId} onChange={event=>{setFromId(event.target.value);const next=cashboxes.find(box=>box.id===event.target.value);setToId(cashboxes.find(box=>box.id!==event.target.value&&box.branch_id===next?.branch_id&&box.currency===next?.currency)?.id||"");}} required><option value="">انتخاب صندوق</option>{cashboxes.map(box=><option key={box.id} value={box.id}>{box.name} — {box.currency}</option>)}</select>
    <label>صندوق مقصد</label><select value={toId} onChange={event=>setToId(event.target.value)} required disabled={!destinations.length}><option value="">انتخاب صندوق هم‌ارز در همین شعبه</option>{destinations.map(box=><option key={box.id} value={box.id}>{box.name} — {box.currency}</option>)}</select>
    <div className="form-grid"><div><label>مقدار انتقال ({source?.currency||"ارز"})</label><input type="number" min="0.00000001" step="any" value={amount} onChange={event=>setAmount(event.target.value)} required/></div><div><label>توضیحات</label><input value={description} onChange={event=>setDescription(event.target.value)} maxLength={250}/></div></div>
    {!destinations.length&&<p className="module-note">صندوق مقصد هم‌ارز در همان شعبه موجود نیست.</p>}
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!fromId||!toId||!amount.trim()||!destinations.length}>{busy?"در حال ثبت…":"ثبت انتقال"}</button></div>
  </form>
 </div>;
}

function CashboxCreateModal({organization,onClose,onCreated}){
 const [branches,setBranches]=useState([]);
 const [currencies,setCurrencies]=useState([]);
 const [branchId,setBranchId]=useState("");
 const [currency,setCurrency]=useState("AFN");
 const [code,setCode]=useState("");
 const [name,setName]=useState("");
 const [opening,setOpening]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const [branchResponse,currencyResponse]=await Promise.all([
     fetch(`/api/organizations/${organization.id}/branches/`,{credentials:"same-origin"}),
     fetch("/api/currencies/",{credentials:"same-origin"})
    ]);
    const [branchData,currencyData]=await Promise.all([branchResponse.json(),currencyResponse.json()]);
    if(!branchResponse.ok||!currencyResponse.ok)throw new Error(branchData.detail||currencyData.detail||"بارگذاری اطلاعات ناموفق بود.");
    if(!active)return;
    setBranches(branchData.branches||[]);setCurrencies(currencyData.currencies||[]);
    setBranchId(branchData.branches?.[0]?.id||"");
    setCurrency(currencyData.currencies?.find(c=>c.code==="AFN")?.code||currencyData.currencies?.[0]?.code||"");
   }catch(err){if(active)setError(err.message||"بارگذاری فرم ناموفق بود.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 async function submit(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const payload={branch_id:branchId,currency,code,name};
   if(opening.trim())payload.opening_balance=opening;
   const response=await fetch(`/api/organizations/${organization.id}/cashboxes/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify(payload)
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ایجاد صندوق انجام نشد.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ایجاد صندوق.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ایجاد صندوق جدید</h2><p>صندوق به یک شعبه و یک ارز مشخص وابسته است.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت شعبه‌ها و ارزها…</p>:<>
    <label>شعبه</label><select value={branchId} onChange={e=>setBranchId(e.target.value)} required>{branches.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select>
    <label>ارز صندوق</label><select value={currency} onChange={e=>setCurrency(e.target.value)}>{currencies.map(c=><option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}</select>
    <div className="form-grid"><div><label>کد صندوق</label><input value={code} onChange={e=>setCode(e.target.value)} required/></div><div><label>نام صندوق</label><input value={name} onChange={e=>setName(e.target.value)} required/></div></div>
    <label>موجودی افتتاحیه (اختیاری)</label><input type="number" min="0" step="any" value={opening} onChange={e=>setOpening(e.target.value)} placeholder="در صورت نیاز وارد کنید"/>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!branches.length||!currencies.length}>{busy?"در حال ایجاد…":"ایجاد صندوق"}</button></div>
  </form>
 </div>;
}




function CashVoucherCreateModal({organization,onClose,onCreated}){
 const [cashboxes,setCashboxes]=useState([]),[cashboxId,setCashboxId]=useState("");
 const [kind,setKind]=useState("expense"),[category,setCategory]=useState("OFFICE");
 const [description,setDescription]=useState(""),[amount,setAmount]=useState("");
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState("");
 React.useEffect(()=>{let active=true;fetch(`/api/organizations/${organization.id}/cashboxes/`,{credentials:"same-origin"}).then(async response=>{const data=await response.json();if(!response.ok)throw new Error(data.detail||"دریافت صندوق‌ها ناموفق بود.");if(active){const items=(data.cashboxes||[]).filter(x=>x.is_active);setCashboxes(items);setCashboxId(items[0]?.id||"");}}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[organization?.id]);
 async function submit(e){e.preventDefault();setBusy(true);setError("");try{
  const cr=await fetch("/api/auth/csrf/",{credentials:"same-origin"}),csrf=await cr.json();
  const response=await fetch(`/api/organizations/${organization.id}/cash-vouchers/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({kind,category_code:category,description,amount,cashbox_id:cashboxId})});
  const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"ثبت سند ناموفق بود.");onCreated(data);
 }catch(e){setError(e.message||"خطا در ثبت سند.");}finally{setBusy(false);}}
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}><form className="modal" onSubmit={submit}>
  <div className="modal-head"><div><h2>ثبت مصرف یا عاید</h2><p>سند ابتدا در انتظار تأیید می‌ماند؛ ثبت‌کننده نمی‌تواند خودش آن را تأیید کند.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
  {loading?<p>در حال دریافت صندوق‌ها…</p>:<>
   <label>نوع سند</label><select value={kind} onChange={e=>setKind(e.target.value)}><option value="expense">مصرف</option><option value="income">عاید</option></select>
   <label>کد دسته‌بندی حسابداری</label><input value={category} onChange={e=>setCategory(e.target.value)} pattern="[A-Za-z0-9_-]{2,40}" maxLength={40} required placeholder="مثلاً RENT یا UTILITIES"/>
   <label>صندوق پرداخت / دریافت</label><select value={cashboxId} onChange={e=>setCashboxId(e.target.value)} required>{cashboxes.map(b=><option key={b.id} value={b.id}>{b.name} · {b.currency} · {b.branch_name||b.branch_id}</option>)}</select>
   <label>مقدار ({cashboxes.find(b=>b.id===cashboxId)?.currency||""})</label><input type="number" min="0.00000001" step="any" value={amount} onChange={e=>setAmount(e.target.value)} required/>
   <label>شرح سند</label><input value={description} onChange={e=>setDescription(e.target.value)} maxLength={250} required/>
   {!cashboxes.length&&<p className="auth-error">صندوق فعال موجود نیست.</p>}
  </>}
  {error&&<div className="auth-error" role="alert">{error}</div>}
  <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!cashboxId}>{busy?"در حال ثبت…":"ثبت برای تأیید"}</button></div>
 </form></div>;
}
\nfunction BankAccountCreateModal({organization,onClose,onCreated}){
 const [branches,setBranches]=useState([]),[currencies,setCurrencies]=useState([]);
 const [branchId,setBranchId]=useState(""),[currency,setCurrency]=useState("AFN");
 const [code,setCode]=useState(""),[bankName,setBankName]=useState(""),[accountName,setAccountName]=useState(""),[accountNumber,setAccountNumber]=useState("");
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState("");
 React.useEffect(()=>{let active=true;(async()=>{try{
  const [br,cu]=await Promise.all([fetch(`/api/organizations/${organization.id}/branches/`),fetch("/api/currencies/")]);
  const [b,c]=await Promise.all([br.json(),cu.json()]);if(!br.ok||!cu.ok)throw new Error(b.detail||c.detail||"بارگذاری اطلاعات ناموفق بود.");
  if(active){setBranches(b.branches||[]);setCurrencies(c.currencies||[]);setBranchId(b.branches?.[0]?.id||"");setCurrency(c.currencies?.find(x=>x.code==="AFN")?.code||c.currencies?.[0]?.code||"");}
 }catch(e){if(active)setError(e.message);}finally{if(active)setLoading(false);}})();return()=>{active=false;};},[organization?.id]);
 async function submit(e){e.preventDefault();setBusy(true);setError("");try{
  const cr=await fetch("/api/auth/csrf/",{credentials:"same-origin"}),csrf=await cr.json();
  const response=await fetch(`/api/organizations/${organization.id}/banks/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({code,bank_name:bankName,account_name:accountName,account_number:accountNumber,branch_id:branchId,currency})});
  const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"ثبت حساب بانکی ناموفق بود.");onCreated(data);
 }catch(e){setError(e.message||"خطا در ثبت حساب.");}finally{setBusy(false);}}
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}><form className="modal" onSubmit={submit}>
  <div className="modal-head"><div><h2>ثبت حساب بانکی</h2><p>شماره حساب در فهرست فقط به شکل ماسک‌شده نمایش داده می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
  {loading?<p>در حال دریافت اطلاعات…</p>:<>
   <label>شعبه</label><select value={branchId} onChange={e=>setBranchId(e.target.value)} required>{branches.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select>
   <div className="form-grid"><div><label>کد حساب</label><input value={code} onChange={e=>setCode(e.target.value)} required maxLength={30}/></div><div><label>نام بانک</label><input value={bankName} onChange={e=>setBankName(e.target.value)} required maxLength={120}/></div></div>
   <label>نام صاحب حساب / عنوان حساب</label><input value={accountName} onChange={e=>setAccountName(e.target.value)} required maxLength={160}/>
   <label>شماره حساب</label><input value={accountNumber} onChange={e=>setAccountNumber(e.target.value)} required maxLength={80}/>
   <label>ارز حساب</label><select value={currency} onChange={e=>setCurrency(e.target.value)}>{currencies.map(c=><option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}</select>
  </>}
  {error&&<div className="auth-error" role="alert">{error}</div>}
  <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!branches.length||!currencies.length}>{busy?"در حال ثبت…":"ثبت حساب بانکی"}</button></div>
 </form></div>;
}


function BankReconciliationCreateModal({organization,onClose,onCreated}){
 const [banks,setBanks]=useState([]),[bankId,setBankId]=useState("");
 const [statementDate,setStatementDate]=useState(new Date().toISOString().slice(0,10));
 const [statementBalance,setStatementBalance]=useState(""),[note,setNote]=useState("");
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState("");
 React.useEffect(()=>{let active=true;fetch(`/api/organizations/${organization.id}/banks/`,{credentials:"same-origin"}).then(async r=>{const d=await r.json();if(!r.ok)throw new Error(d.detail||"دریافت حساب‌های بانکی ناموفق بود.");return d;}).then(d=>{if(active){setBanks(d.bank_accounts||[]);setBankId(d.bank_accounts?.[0]?.id||"");}}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[organization?.id]);
 async function submit(e){e.preventDefault();setBusy(true);setError("");try{
  const cr=await fetch("/api/auth/csrf/",{credentials:"same-origin"}),csrf=await cr.json();
  const response=await fetch(`/api/organizations/${organization.id}/banks/reconciliations/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({bank_account_id:bankId,statement_date:statementDate,statement_balance:statementBalance,note})});
  const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"ثبت صورت‌حساب ناموفق بود.");onCreated(data);
 }catch(e){setError(e.message||"خطا در ثبت صورت‌حساب.");}finally{setBusy(false);}}
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}><form className="modal" onSubmit={submit}>
  <div className="modal-head"><div><h2>ثبت صورت‌حساب بانکی</h2><p>مانده دفترکل در تاریخ صورت‌حساب ذخیره و با مانده بانک مقایسه می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
  {loading?<p>در حال دریافت حساب‌ها…</p>:<>
   <label>حساب بانکی</label><select value={bankId} onChange={e=>setBankId(e.target.value)}>{banks.filter(b=>b.is_active).map(b=><option key={b.id} value={b.id}>{b.bank_name} · {b.account_name} ({b.currency})</option>)}</select>
   <label>تاریخ صورت‌حساب</label><input type="date" value={statementDate} onChange={e=>setStatementDate(e.target.value)} required/>
   <label>مانده طبق صورت‌حساب ({banks.find(b=>b.id===bankId)?.currency||""})</label><input type="number" step="any" value={statementBalance} onChange={e=>setStatementBalance(e.target.value)} required/>
   <label>یادداشت (اختیاری)</label><input value={note} onChange={e=>setNote(e.target.value)} maxLength={250}/>
  </>}
  {error&&<div className="auth-error" role="alert">{error}</div>}
  <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!bankId}>{busy?"در حال ثبت…":"ثبت برای تطبیق"}</button></div>
 </form></div>;
}

function BankTransferModal({organization,onClose,onCreated}){
 const [banks,setBanks]=useState([]),[cashboxes,setCashboxes]=useState([]);
 const [bankId,setBankId]=useState(""),[cashboxId,setCashboxId]=useState(""),[direction,setDirection]=useState("deposit"),[amount,setAmount]=useState(""),[description,setDescription]=useState("");
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState("");
 React.useEffect(()=>{let active=true;Promise.all([fetch(`/api/organizations/${organization.id}/banks/`),fetch(`/api/organizations/${organization.id}/cashboxes/`)]).then(async rs=>{const values=await Promise.all(rs.map(r=>r.json()));if(rs.some(r=>!r.ok))throw new Error(values.find(x=>x.detail)?.detail||"بارگذاری اطلاعات ناموفق بود.");if(active){setBanks(values[0].bank_accounts||[]);setCashboxes(values[1].cashboxes||[]);setBankId(values[0].bank_accounts?.[0]?.id||"");}}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[organization?.id]);
 const bank=banks.find(x=>x.id===bankId),availableBoxes=cashboxes.filter(x=>x.is_active&&bank&&x.currency===bank.currency&&x.branch_id===bank.branch_id);
 React.useEffect(()=>{if(!availableBoxes.some(x=>x.id===cashboxId))setCashboxId(availableBoxes[0]?.id||"");},[bankId,banks,cashboxes]);
 async function submit(e){e.preventDefault();setBusy(true);setError("");try{
  const cr=await fetch("/api/auth/csrf/",{credentials:"same-origin"}),csrf=await cr.json();
  const response=await fetch(`/api/organizations/${organization.id}/banks/transfers/`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},body:JSON.stringify({bank_account_id:bankId,cashbox_id:cashboxId,direction,amount,description})});
  const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||"انتقال وجه انجام نشد.");onCreated(data);
 }catch(e){setError(e.message||"خطا در انتقال وجه.");}finally{setBusy(false);}}
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}><form className="modal" onSubmit={submit}>
  <div className="modal-head"><div><h2>انتقال میان بانک و صندوق</h2><p>انتقال فقط در همان شعبه و همان ارز مجاز است.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
  {loading?<p>در حال دریافت حساب‌ها…</p>:<>
   <label>حساب بانکی</label><select value={bankId} onChange={e=>setBankId(e.target.value)}>{banks.map(b=><option key={b.id} value={b.id}>{b.bank_name} · {b.account_name} ({b.currency})</option>)}</select>
   <label>صندوق مرتبط</label><select value={cashboxId} onChange={e=>setCashboxId(e.target.value)}>{availableBoxes.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select>
   <label>نوع انتقال</label><select value={direction} onChange={e=>setDirection(e.target.value)}><option value="deposit">واریز از صندوق به بانک</option><option value="withdrawal">برداشت از بانک به صندوق</option></select>
   <label>مقدار ({bank?.currency||""})</label><input type="number" min="0" step="any" value={amount} onChange={e=>setAmount(e.target.value)} required/>
   <label>شرح (اختیاری)</label><input value={description} onChange={e=>setDescription(e.target.value)} maxLength={250}/>
   {!availableBoxes.length&&<p className="auth-error">برای این حساب بانکی، صندوق فعال هم‌شعبه و هم‌ارز پیدا نشد.</p>}
  </>}
  {error&&<div className="auth-error" role="alert">{error}</div>}
  <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!bankId||!cashboxId||!availableBoxes.length}>{busy?"در حال ثبت…":"ثبت انتقال"}</button></div>
 </form></div>;
}

function RateCreateModal({organization,onClose,onCreated}){
 const [branches,setBranches]=useState([]);
 const [currencies,setCurrencies]=useState([]);
 const [branchId,setBranchId]=useState("");
 const [base,setBase]=useState("USD");
 const [quote,setQuote]=useState("AFN");
 const [buy,setBuy]=useState("");
 const [sell,setSell]=useState("");
 const [busy,setBusy]=useState(false);
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const baseUrl=`/api/organizations/${organization.id}`;
    const [br,cu]=await Promise.all([
     fetch(baseUrl+"/branches/",{credentials:"same-origin"}).then(r=>r.json()),
     fetch("/api/currencies/",{credentials:"same-origin"}).then(r=>r.json())
    ]);
    if(!active)return;
    setBranches(br.branches||[]);setCurrencies(cu.currencies||[]);
    if(!(cu.currencies||[]).some(c=>c.code==="USD"))setBase(cu.currencies?.[0]?.code||"");
    if(!(cu.currencies||[]).some(c=>c.code==="AFN"))setQuote(cu.currencies?.[1]?.code||"");
   }catch(err){if(active)setError(err.message||"بارگذاری ارزها ناموفق بود.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id]);
 React.useEffect(()=>{if(base===quote)setQuote(currencies.find(c=>c.code!==base)?.code||"");},[base,currencies,quote]);
 async function submit(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/rates/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({branch_id:branchId||null,base_currency:base,quote_currency:quote,buy_rate:buy,sell_rate:sell,effective_at:new Date().toISOString()})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ثبت نرخ انجام نشد.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت نرخ.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت نرخ ارز</h2><p>نرخ به‌صورت سازمانی یا مخصوص یک شعبه ثبت می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت فهرست ارزها…</p>:<>
    <label>دامنه نرخ</label><select value={branchId} onChange={e=>setBranchId(e.target.value)}><option value="">تمام سازمان</option>{branches.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select>
    <div className="form-grid"><div><label>ارز پایه</label><select value={base} onChange={e=>setBase(e.target.value)}>{currencies.map(c=><option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}</select></div><div><label>ارز مقابل</label><select value={quote} onChange={e=>setQuote(e.target.value)}>{currencies.filter(c=>c.code!==base).map(c=><option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}</select></div></div>
    <div className="form-grid"><div><label>نرخ خرید</label><input type="number" min="0" step="any" value={buy} onChange={e=>setBuy(e.target.value)} required/></div><div><label>نرخ فروش</label><input type="number" min="0" step="any" value={sell} onChange={e=>setSell(e.target.value)} required/></div></div>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!currencies.length}>{busy?"در حال ثبت…":"ثبت نرخ"}</button></div>
  </form>
 </div>;
}


function CustomerEditModal({organization,customer,onClose,onSaved}){
 const [customerNo,setCustomerNo]=useState(customer.customer_no||"");
 const [fullName,setFullName]=useState(customer.full_name||"");
 const [phone,setPhone]=useState(customer.phone||"");
 const [nationalId,setNationalId]=useState(customer.national_id||"");
 const [address,setAddress]=useState(customer.address||"");
 const [status,setStatus]=useState(customer.status||"active");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 async function submit(event){
  event.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/customers/${customer.id}/`,{
    method:"PATCH",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({customer_no:customerNo.trim(),full_name:fullName.trim(),phone:phone.trim(),national_id:nationalId.trim(),address:address.trim(),status})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ویرایش مشتری انجام نشد.");
   onSaved(data);
  }catch(err){setError(err.message||"خطا در ویرایش مشتری.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={event=>event.target===event.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ویرایش پرونده مشتری</h2><p>تغییرات در همین سازمان ثبت و حسابرسی می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose} disabled={busy}>×</button></div>
   <div className="form-grid"><div><label>کد مشتری</label><input value={customerNo} onChange={event=>setCustomerNo(event.target.value)} required maxLength={40}/></div><div><label>نام کامل</label><input value={fullName} onChange={event=>setFullName(event.target.value)} required maxLength={180}/></div></div>
   <div className="form-grid"><div><label>شماره تماس</label><input value={phone} onChange={event=>setPhone(event.target.value)} maxLength={40}/></div><div><label>شماره تذکره / شناسه</label><input value={nationalId} onChange={event=>setNationalId(event.target.value)} maxLength={80}/></div></div>
   <label>نشانی</label><textarea value={address} onChange={event=>setAddress(event.target.value)} rows={2}/>
   <label>وضعیت</label><select value={status} onChange={event=>setStatus(event.target.value)}><option value="active">فعال</option><option value="blocked">مسدود</option></select>
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||!customerNo.trim()||!fullName.trim()}>{busy?"در حال ذخیره…":"ذخیره تغییرات"}</button></div>
  </form>
 </div>;
}

function CustomerCreateModal({organization,onClose,onCreated}){
 const [customerNo,setCustomerNo]=useState("");
 const [fullName,setFullName]=useState("");
 const [phone,setPhone]=useState("");
 const [nationalId,setNationalId]=useState("");
 const [address,setAddress]=useState("");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 async function submit(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/customers/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({customer_no:customerNo,full_name:fullName,phone,national_id:nationalId,address})
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ثبت مشتری انجام نشد.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت مشتری.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت مشتری جدید</h2><p>مشخصات مشتری در همین سازمان ذخیره می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   <div className="form-grid"><div><label>کد مشتری</label><input value={customerNo} onChange={e=>setCustomerNo(e.target.value)} required maxLength={40}/></div><div><label>نام کامل</label><input value={fullName} onChange={e=>setFullName(e.target.value)} required maxLength={180}/></div></div>
   <div className="form-grid"><div><label>شماره تماس</label><input value={phone} onChange={e=>setPhone(e.target.value)}/></div><div><label>شماره تذکره / شناسه</label><input value={nationalId} onChange={e=>setNationalId(e.target.value)} maxLength={80}/></div></div>
   <label>نشانی</label><input value={address} onChange={e=>setAddress(e.target.value)}/>
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy}>{busy?"در حال ثبت…":"ثبت مشتری"}</button></div>
  </form>
 </div>;
}

function TransactionCreateModal({organization,preferredBranchId,onClose,onCreated}){
 const [branches,setBranches]=useState([]);
 const [currencies,setCurrencies]=useState([]);
 const [cashboxes,setCashboxes]=useState([]);
 const [customers,setCustomers]=useState([]);
 const [exchangeRates,setExchangeRates]=useState([]);
 const [branchId,setBranchId]=useState("");
 const [kind,setKind]=useState("exchange");
 const [fromCurrency,setFromCurrency]=useState("");
 const [toCurrency,setToCurrency]=useState("");
 const [fromCashboxId,setFromCashboxId]=useState("");
 const [toCashboxId,setToCashboxId]=useState("");
 const [customerId,setCustomerId]=useState("");
 const [fromAmount,setFromAmount]=useState("");
 const [rate,setRate]=useState("");
 const [busy,setBusy]=useState(false);
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState("");
 React.useEffect(()=>{
  let active=true;
  (async()=>{
   try{
    const base=`/api/organizations/${organization.id}`;
    const get=async(path)=>{const r=await fetch(path,{credentials:"same-origin"});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.detail||"دریافت اطلاعات ناموفق بود.");return d;};
    const [branchData,currencyData,cashboxData,customerData,rateData]=await Promise.all([
     get(base+"/branches/"),get("/api/currencies/"),get(base+"/cashboxes/"),get(base+"/customers/"),get(base+"/rates/")
    ]);
    if(!active)return;
    const branchList=branchData.branches||[];
    const currencyList=currencyData.currencies||[];
    setBranches(branchList);setCurrencies(currencyList);
    setCashboxes(cashboxData.cashboxes||[]);setCustomers(customerData.customers||[]);setExchangeRates(rateData.rates||[]);
    setBranchId(branchList.some(b=>b.id===preferredBranchId)?preferredBranchId:(branchList[0]?.id||""));
    setFromCurrency(currencyList.find(c=>c.code==="USD")?.code||currencyList[0]?.code||"");
    setToCurrency(currencyList.find(c=>c.code==="AFN")?.code||currencyList[1]?.code||"");
   }catch(err){if(active)setError(err.message||"بارگذاری فرم انجام نشد.");}
   finally{if(active)setLoading(false);}
  })();
  return ()=>{active=false;};
 },[organization?.id,preferredBranchId]);
 const sourceBoxes=cashboxes.filter(c=>c.branch_id===branchId&&c.currency===fromCurrency&&c.is_active);
 const destinationBoxes=cashboxes.filter(c=>c.branch_id===branchId&&c.currency===toCurrency&&c.is_active);
 React.useEffect(()=>{if(!sourceBoxes.some(c=>c.id===fromCashboxId))setFromCashboxId(sourceBoxes[0]?.id||"");},[branchId,fromCurrency,cashboxes,fromCashboxId]);
 React.useEffect(()=>{if(!destinationBoxes.some(c=>c.id===toCashboxId))setToCashboxId(destinationBoxes[0]?.id||"");},[branchId,toCurrency,cashboxes,toCashboxId]);
 React.useEffect(()=>{if(toCurrency===fromCurrency){const next=currencies.find(c=>c.code!==fromCurrency);setToCurrency(next?.code||"");}},[fromCurrency,currencies,toCurrency]);
 React.useEffect(()=>{
  const now=Date.now();
  const eligible=exchangeRates.filter(r=>(!r.effective_at||new Date(r.effective_at).getTime()<=now)&&(r.branch_id===branchId||r.branch_id===null));
  const sortRates=(items)=>items.sort((a,b)=>(a.branch_id===branchId?-1:1)-(b.branch_id===branchId?-1:1)||new Date(b.effective_at)-new Date(a.effective_at));
  const direct=sortRates(eligible.filter(r=>r.base_currency===fromCurrency&&r.quote_currency===toCurrency));
  const inverse=sortRates(eligible.filter(r=>r.base_currency===toCurrency&&r.quote_currency===fromCurrency));
  if(direct[0])setRate(kind==="sell"?direct[0].sell_rate:direct[0].buy_rate);
  else if(inverse[0]){const sourceRate=kind==="sell"?inverse[0].buy_rate:inverse[0].sell_rate;setRate((1/Number(sourceRate)).toFixed(10));}
  else setRate("");
 },[exchangeRates,fromCurrency,toCurrency,branchId,kind]);
 async function submit(e){
  e.preventDefault();setBusy(true);setError("");
  try{
   if(!branchId||!fromCashboxId||!toCashboxId)throw new Error("برای هر دو ارز، صندوق فعال در شعبه انتخاب‌شده لازم است.");
   const csrfResponse=await fetch("/api/auth/csrf/",{credentials:"same-origin"});
   const csrf=await csrfResponse.json();
   const response=await fetch(`/api/organizations/${organization.id}/transactions/`,{
    method:"POST",credentials:"same-origin",
    headers:{"Content-Type":"application/json","X-CSRFToken":csrf.csrfToken},
    body:JSON.stringify({
     branch_id:branchId,reference:"NX-"+Date.now(),kind,
     from_currency:fromCurrency,to_currency:toCurrency,
     from_cashbox_id:fromCashboxId,to_cashbox_id:toCashboxId,
     customer_id:customerId||null,from_amount:fromAmount,rate
    })
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||"ثبت پیش‌نویس معامله ناموفق بود.");
   onCreated(data);
  }catch(err){setError(err.message||"خطا در ثبت معامله.");}
  finally{setBusy(false);}
 }
 return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&!busy&&onClose()}>
  <form className="modal" onSubmit={submit}>
   <div className="modal-head"><div><h2>ثبت معامله جدید</h2><p>معامله ابتدا به‌صورت پیش‌نویس ثبت می‌شود.</p></div><button type="button" className="icon-btn" onClick={onClose}>×</button></div>
   {loading?<p>در حال دریافت شعبه‌ها، ارزها و صندوق‌ها…</p>:<>
    <label>شعبه</label><select value={branchId} onChange={e=>setBranchId(e.target.value)} required>{branches.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select>
    <label>نوع معامله</label><select value={kind} onChange={e=>setKind(e.target.value)}><option value="buy">خرید ارز</option><option value="sell">فروش ارز</option><option value="exchange">تبدیل ارز</option></select>
    <label>مشتری (اختیاری)</label><select value={customerId} onChange={e=>setCustomerId(e.target.value)}><option value="">بدون ثبت مشتری</option>{customers.map(c=><option key={c.id} value={c.id}>{c.full_name} · {c.customer_no}</option>)}</select>
    <div className="form-grid"><div><label>ارز دریافتی</label><select value={fromCurrency} onChange={e=>setFromCurrency(e.target.value)}>{currencies.map(c=><option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}</select></div><div><label>صندوق دریافتی</label><select value={fromCashboxId} onChange={e=>setFromCashboxId(e.target.value)}>{sourceBoxes.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></div></div>
    <div className="form-grid"><div><label>ارز پرداختی</label><select value={toCurrency} onChange={e=>setToCurrency(e.target.value)}>{currencies.filter(c=>c.code!==fromCurrency).map(c=><option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}</select></div><div><label>صندوق پرداختی</label><select value={toCashboxId} onChange={e=>setToCashboxId(e.target.value)}>{destinationBoxes.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></div></div>
    <div className="form-grid"><div><label>مبلغ دریافتی</label><input type="number" min="0" step="any" value={fromAmount} onChange={e=>setFromAmount(e.target.value)} required/></div><div><label>نرخ تبدیل</label><input type="number" min="0" step="any" value={rate} onChange={e=>setRate(e.target.value)} required/></div></div>
   </>}
   {error&&<div className="auth-error" role="alert">{error}</div>}
   <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>انصراف</button><button className="btn primary" disabled={busy||loading||!branches.length}>{busy?"در حال ثبت…":"ثبت پیش‌نویس معامله"}</button></div>
  </form>
 </div>;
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
