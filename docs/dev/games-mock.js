// A stand-in for the home page's game stone (brain/games.py), for trying a game on the keep page alone:
//   open keep.html, then in the console:  await import('./dev/games-mock.js'); mock('draughts', 'rooken')
// mock(game, first = 'visitor' | 'rooken', auto = true): a table with you as the player; with auto, the
// visitor's moves are made for you (his engine at strength .6). Tali and hundreds throws are rolled here, as the server would.
// mockLog: every move taken ([side, moment, move]). reachLog(): where his hand was at each touch of his next move.
// Or open keep.html?mock for a small picker in the corner: any game, who goes first, and whether your side plays itself.
window.mockLog = [];
window.mock = (game, first = 'visitor', auto = true) => {
  const k = window.__keep, G = k.G;
  clearInterval(window.mockAuto);
  const T = { id: 'mk' + Math.random().toString(36).slice(2, 8), game, name: 'Ada', status: 'playing', first, moves: [],
              lines: [], result: null, strength: .8, reason: '', speaking: false };
  window.mockT = T;
  const push = () => k.gameUpdate({ table: JSON.parse(JSON.stringify(T)), me: 'player' });
  const faces = [1, 3, 3, 3, 3, 4, 4, 4, 4, 6];
  G.send = msg => {
    if (msg.kind !== 'move') return;
    setTimeout(() => {
      if (msg.n !== T.moves.length || T.status !== 'playing') return;
      let m = msg.move;
      if (game === 'tali' && m.a === 'throw') m = { a: 'throw', r: [0, 0, 0, 0].map(() => faces[Math.floor(Math.random() * 10)]) };
      if (game === 'hundreds' && m.a === 'throw') {
        const before = G.mod.replay(G.mod.GAMES.hundreds, T.moves), left = before.dice ? before.dice.length - m.keep.length || 6 : 6;
        m = { a: 'throw', keep: m.keep, r: Array.from({ length: left }, () => 1 + Math.floor(Math.random() * 6)) };
      }
      T.moves.push(m);
      const gm = G.mod.GAMES[game], end = gm.over(G.mod.replay(gm, T.moves));
      if (end) { T.status = 'over'; T.result = end.winner === null ? 'drew' : (end.winner === 0) === (first === 'rooken') ? 'won' : 'lost'; }
      window.mockLog.push([msg.side, msg.moment, JSON.stringify(m)]);
      push();
    }, 250);
  };
  push();
  let busy = false;
  if (auto) window.mockAuto = setInterval(() => {
    if (busy || !G.mod || T.status !== 'playing' || !G.seatedSent || G.reach || G.shown !== G.moves.length || G.awaiting?.n === T.moves.length) return;
    const gm = G.mod.GAMES[game], pos = G.mod.replay(gm, T.moves);
    if (pos.turn !== (first === 'visitor' ? 0 : 1) || gm.over(pos)) return;
    busy = true;
    setTimeout(() => {
      const n = T.moves.length, r = gm.think(pos, .6);
      G.send({ kind: 'move', n, move: r.move, side: 'visitor', moment: '' });
      setTimeout(() => { busy = false; }, 400);
    }, 700);
  }, 300);
  return T.id;
};
window.reachLog = async () => {
  const G = window.__keep.G, K = window.__keep.K, out = [];
  for (let i = 0; i < 6000 && !G.reach; i++) await new Promise(r => setTimeout(r, 50));
  const R = G.reach, best = R.steps.map(() => 9);
  while (G.reach === R) {
    const v = K.root.position.clone(); K.arms[R.side].knuckle.getWorldPosition(v);
    const b = G.board3d.group.worldToLocal(v);
    R.steps.forEach((s, j) => { best[j] = Math.min(best[j], Math.hypot(b.x - s.at[0], b.z - s.at[1])); });
    await new Promise(r => setTimeout(r, 25));
  }
  R.steps.forEach((s, j) => out.push({ at: s.at.map(x => +x.toFixed(3)), closest: +best[j].toFixed(3) }));
  return out;
};

// ---- the picker (keep.html?mock): try any game on this screen alone. Nothing here reaches the home page's
// stone or his allowance: no lines from him, and nothing goes to his memory.
(function picker() {
  if (document.getElementById('mockPick')) return;
  const games = [['tictactoe', 'Tic-tac-toe'], ['morris', "Nine men's morris"], ['draughts', 'Draughts'], ['chess', 'Chess'],
                 ['hnefatafl', 'Hnefatafl'], ['foxgeese', 'Fox and geese'], ['tali', 'Tali'], ['hundreds', 'Hundreds']];
  const box = document.createElement('div');
  box.id = 'mockPick';
  box.style.cssText = 'position:fixed;left:10px;bottom:10px;z-index:9999;padding:8px 10px;background:rgba(20,16,12,.88);color:#e8dcc0;'
    + 'border:1px solid #6b5536;border-radius:6px;font:15px VT323,monospace;display:flex;gap:6px;align-items:center;flex-wrap:wrap;max-width:min(94vw,560px)';
  const sel = (opts, title) => { const e = document.createElement('select'); e.title = title; e.style.font = 'inherit';
    for (const [v, t] of opts) e.append(new Option(t, v)); return e; };
  const game = sel(games, 'Which game'), first = sel([['visitor', 'You go first'], ['rooken', 'He goes first']], 'Who goes first');
  game.value = 'hundreds';
  const auto = Object.assign(document.createElement('input'), { type: 'checkbox', title: 'Your moves are made for you' });
  const autoL = document.createElement('label'); autoL.append(auto, ' Play my side for me'); autoL.style.cursor = 'pointer';
  const btn = (t, f) => { const b = document.createElement('button'); b.textContent = t; b.style.font = 'inherit'; b.onclick = f; return b; };
  const start = btn('Start', () => {
    if (!window.__keep?.G) return;
    [...document.querySelectorAll('button')].find(b => b.textContent === 'Keep watching')?.click();   // (the jester's card, if it's up)
    mock(game.value, first.value, auto.checked);
  });
  const end = btn('End', () => { clearInterval(window.mockAuto); window.__keep?.gameUpdate?.({ table: null, me: 'free' }); });
  const tag = document.createElement('span'); tag.textContent = 'Practice stone (this screen only)'; tag.style.cssText = 'opacity:.7;width:100%';
  box.append(tag, game, first, autoL, start, end);
  document.body.appendChild(box);
})();
