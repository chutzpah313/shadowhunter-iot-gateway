// Writes conf.json once, with a random super-user name that never leaves the VM.
const fs = require('fs'), crypto = require('crypto');
if (fs.existsSync('/app/conf.json')) { console.log('conf.json already exists'); process.exit(0); }
const su = 'S' + crypto.randomBytes(18).toString('hex');
const conf = { db: 'sqlite', dbpass: '', cseBase: 'Mobius', cseId: '/Mobius2', spId: '//grp9.lab',
  superUser: su, csebaseport: '7579', acpiAttachPolicy: 'creator', acpDenyLog: 'all',
  allowedAeIds: ['Csensor01', 'Csensor02b', 'Cbridge', 'Cdashboard', 'CAdmin', su] };
fs.writeFileSync('/app/conf.json', JSON.stringify(conf, null, 2), { mode: 0o600 });
require('/app/mobius/conf_seal').seal('/app/conf.json', conf);
console.log('conf.json created');
