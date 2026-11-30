// Shared game data (used by the game and by the parent panel)
/* =====================================================================
   TEAMS & CARDS  (kits rendered in Blender; crests are simple shields in team colours)
===================================================================== */
const TEAMS = {
  mta:['מכבי תל אביב','MTA','solid','#ffd200','#1a4fd6'], isr:['נבחרת ישראל','ISR','solid','#1a4fd6','#ffd200'],
  bra:['ברזיל','BRA','solid','#ffd200','#1a4fd6'], city:["מנצ'סטר סיטי",'MCFC','solid','#3d8fe8','#0a1a4a'],
  che:["צ'לסי",'CFC','solid','#1a4fd6','#ffd200'], fcb:['ברצלונה','FCB','stripes','#1a4fd6','#0a1a4a'],
  int:['אינטר','INT','stripes','#1a4fd6','#0a1a4a'], nap:['נאפולי','SSCN','solid','#3d8fe8','#0a1a4a'],
  rm:['ריאל מדריד','RM','solid','#0a1a4a','#ffc83d'], arg:['ארגנטינה','ARG','stripes','#3d8fe8','#0a1a4a'],
  nsr:['אל נאסר','NSR','solid','#ffd200','#0f3a9e'],
};
function lum(h){ const n=parseInt(h.slice(1),16); return (0.3*(n>>16)+0.59*((n>>8)&255)+0.11*(n&255))/255; }
function crestSVG(ti){
  const [, ab, pat, c1, c2] = TEAMS[ti], id='cl'+ti;
  let fill = `<rect width="100" height="104" fill="${c1}"/>`;
  if(pat==='stripes') for(let x=10;x<100;x+=20) fill += `<rect x="${x}" width="10" height="104" fill="${c2}"/>`;
  if(pat==='center') fill += `<rect x="40" width="20" height="104" fill="${c2}"/>`;
  if(pat==='sleeves') fill += `<rect width="100" height="30" fill="${c2}"/>`;
  if(pat==='band') fill += `<rect y="38" width="100" height="24" fill="${c2}"/>`;
  const tc = lum(c1) > .6 && pat!=='stripes' && pat!=='center' ? '#0a1a4a' : '#fff', sc = tc==='#fff' ? '#000' : '#fff';
  const fs = ab.length>3 ? 22 : ab.length>2 ? 27 : 34;
  return `<svg viewBox="0 0 100 104" xmlns="http://www.w3.org/2000/svg"><defs><clipPath id="${id}"><path d="M50 3 L93 15 V50 C93 77 73 93 50 101 C27 93 7 77 7 50 V15 Z"/></clipPath></defs>
    <g clip-path="url(#${id})">${fill}</g><path d="M50 3 L93 15 V50 C93 77 73 93 50 101 C27 93 7 77 7 50 V15 Z" fill="none" stroke="${c2==='#ffffff'&&lum(c1)>.8?'#999':c2}" stroke-width="6"/>
    <path d="M50 3 L93 15 V50 C93 77 73 93 50 101 C27 93 7 77 7 50 V15 Z" fill="none" stroke="rgba(255,255,255,.5)" stroke-width="1.5"/>
    <text x="50" y="${56+fs*.35}" text-anchor="middle" font-family="Arial Black,Arial" font-weight="900" font-size="${fs}" fill="${tc}" stroke="${sc}" stroke-width="1.2" paint-order="stroke">${ab}</text></svg>`;
}
const RAR = {bronze:'ברונזה',silver:'כסף',gold:'זהב',legend:'אגדה'};
const CARDS = [
  ['ערן זהבי','mta','חלוץ','bronze',78], ['דור פרץ','mta','קשר','bronze',74], ['שרן ייני','mta','קשר','bronze',72], ['מנור סולומון','isr','כנף','bronze',77],
  ['אוסקר גלוך','isr','קשר','bronze',76], ['יוסי בניון','isr','קשר','bronze',78], ['טל בן חיים','isr','בלם','bronze',74], ['ליאור רפאלוב','isr','קשר','bronze',75],
  ['רפיניה','bra','כנף','silver',84], ['פיל פודן','city','קשר','silver',85], ['אנזו פרננדס','che','קשר','silver',83], ['פדרי','fcb','קשר','silver',86],
  ['ניקולו ברלה','int','קשר','silver',85], ["חביצ'ה קווארצחליה",'nap','כנף','silver',85], ['לאוטרו מרטינס','int','חלוץ','silver',87], ['רוברט לבנדובסקי','fcb','חלוץ','silver',87],
  ['ארלינג הולאנד','city','חלוץ','gold',91], ['לאמין ימאל','fcb','כנף','gold',90], ["ויניסיוס ג'וניור",'bra','כנף','gold',90], ["ג'וד בלינגהאם",'rm','קשר','gold',90],
  ['קול פאלמר','che','קשר','gold',88], ['קיליאן אמבפה','rm','חלוץ','gold',91],
  ['ליונל מסי','arg','חלוץ','legend',97], ['כריסטיאנו רונאלדו','nsr','חלוץ','legend',96], ['יהלי "הקפטן"','mta','חלוץ','legend',99],
].map(([name,tk,pos,rar,rt],i)=>{
  const s = k => Math.min(99, rt + ((i*7+k*13)%9) - 4);
  const pad = String(i).padStart(2,'0');
  return {id:'c'+(i+1), i, tk, name, pos, rar, rt, team:TEAMS[tk][0], img:`assets/player_${pad}.png`, back:`assets/back_${pad}.png`, st:[s(1),s(2),s(3)]};
});
const NCARDS = CARDS.length;
const CARD = Object.fromEntries(CARDS.map(c=>[c.id,c]));

/* =====================================================================
   LEAGUES  (math + Hebrew)
===================================================================== */
const LEAGUES = [
  {id:'tens',  area:'math', ico:'🔟', t:'ליגת העשרות', d:'עשרות שלמות ועשרות+אחדות', ex:'20 + 10'},
  {id:'u20',   area:'math', ico:'⚽', t:'ליגת ה-20',    d:'חיבור וחיסור עד 20', ex:'13 + 5'},
  {id:'u30',   area:'math', ico:'🚀', t:'ליגת ה-30',    d:'חיבור וחיסור עד 30', ex:'26 − 8'},
  {id:'champ', area:'math', ico:'🏆', t:'ליגת האלופים', d:'הכול ביחד + "מה חסר?"', ex:'9 + ? = 25'},
  {id:'syn',   area:'lang', ico:'🔁', t:'מילים נרדפות', d:'מילה אחרת עם אותה משמעות', ex:'שמח = עליז'},
  {id:'opp',   area:'lang', ico:'↔️', t:'הפכים',        d:'מה ההפך של המילה?', ex:'גדול ↔ קטן'},
  {id:'gender',area:'lang', ico:'⚖️', t:'זכר ונקבה',    d:'הוא ← היא, היא ← הוא', ex:'שחקן ← שחקנית'},
  {id:'plural',area:'lang', ico:'🔢', t:'יחיד ורבים',   d:'אחד ← הרבה', ex:'כדור ← כדורים'},
  {id:'sent',  area:'lang', ico:'✏️', t:'המילה החסרה',  d:'משלימים את המשפט', ex:'השוער ___ את הכדור'},
  {id:'langmix',area:'lang',ico:'🌟', t:'ליגת השפה',    d:'כל סוגי השאלות ביחד', ex:'ערבוב!'},
];
const LG = Object.fromEntries(LEAGUES.map(l=>[l.id,l]));

const LEVELS = ['טירון','כישרון צעיר','שחקן ליגה','כוכב עולה','כוכב הקבוצה','קפטן','שחקן נבחרת','אגדת כדורגל'];
const XP_PER = 120;
const ACHS = [
  ['first_goal','גול ראשון','הבקעת את הגול הראשון שלך!'], ['streak5','על האש 🔥','5 גולים ברצף'], ['streak10','בלתי עציר','10 גולים ברצף'],
  ['perfect','משחק מושלם','10 גולים מתוך 10 בניסיון ראשון'], ['three','שלושה כוכבים','משחק עם 3 כוכבים'],
  ['goals50','מלך השערים','50 גולים בסך הכול'], ['goals150','מכונת גולים','150 גולים בסך הכול'], ['matches5','עונה ראשונה','5 משחקים'],
  ['mathStar','אלוף החשבון','3 כוכבים בליגת חשבון'], ['langStar','אלוף השפה','3 כוכבים בליגת עברית'],
  ['allLeagues','שחקן של כל הליגות','שיחקת בכל 10 הליגות'], ['cards10','אספן','10 קלפים שונים באלבום'], ['legend','אגדה!','השגת קלף אגדה'], ['cardsAll','אלבום מלא','כל הקלפים באלבום!'],
];
