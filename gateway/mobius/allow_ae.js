// Lets one more app or device register.   node allow_ae.js Csensor02b
const fs = require('fs'), conf = JSON.parse(fs.readFileSync('/app/conf.json')), id = process.argv[2];
if (!/^C[A-Za-z0-9]+$/.test(id || '')) throw new Error('give an id such as Csensor02b');
if (conf.allowedAeIds.includes(id)) { console.log('already allowed'); process.exit(0); }
conf.allowedAeIds.splice(-1, 0, id);
fs.writeFileSync('/app/conf.json', JSON.stringify(conf, null, 2), { mode: 0o600 });
require('/app/mobius/conf_seal').seal('/app/conf.json', conf);
console.log('allowed ' + id);
