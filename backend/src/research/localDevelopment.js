const loopback = value => ['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(value);
function localDevelopment(req, res, next) {
  let allowed = loopback(req.socket.remoteAddress) && loopback(req.socket.localAddress);
  const binding = req.socket.server?.address?.();
  allowed &&= Boolean(binding && loopback(binding.address));
  const localURL = value => {
    try { const u = new URL(value); return u.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname) && !u.username && !u.password && u.pathname === '/' && !u.search && !u.hash; }
    catch { return false; }
  };
  allowed &&= localURL(`http://${req.headers.host}/`);
  if (req.headers.origin) allowed &&= localURL(req.headers.origin);
  allowed &&= !req.headers.forwarded && !req.headers['x-forwarded-for'] && !req.headers['x-forwarded-host'] && req.headers['sec-fetch-site'] !== 'cross-site';
  if (req.method === 'POST') allowed &&= req.is('application/json') === 'application/json';
  if (!allowed) return res.status(403).json({code: 'LOCAL_DEVELOPMENT_ONLY', error: 'Esta capacidad requiere backend y navegador locales, con binding de loopback.'});
  res.set('Cache-Control', 'no-store'); res.set('Vary', 'Origin'); next();
}
module.exports = { localDevelopment, loopback };
