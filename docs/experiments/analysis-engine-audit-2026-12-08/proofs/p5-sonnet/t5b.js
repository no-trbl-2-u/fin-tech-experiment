const D={rows:[{sym:"SPY",s:"m6",out:"cash",cm:1,exp:"0010",ret:0.9,bret:0.4,ddr:0.3,cvr:0.5},{sym:"SPY",s:"m6",out:"cash",cm:1,exp:"0011",ret:0.2,bret:0.4,ddr:0.3,cvr:0.5}]};
const M=new Map();D.rows.forEach(r=>M.set([r.sym,r.s,r.out,r.cm].join("|"),r));
const ALL=[...M.values()];
const passOf=r=>r.ret>=r.bret&&r.ddr<=.75&&(!("cvr" in r)||(r.cvr!==null&&r.cvr<=.75));
console.log("page rows:",ALL.length,"exp shown:",ALL[0].exp,"pass:",passOf(ALL[0]));
