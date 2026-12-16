// Wibblet Buddy: a tiny wibblet in the VS Code status bar, called by the name you gave it.
function who() { return (panel && panel.name) || 'your wibblet'; }
// Reacts to errors (diagnostics), test commands that finish in the terminal or as tasks, and git commits.
// Only talks to Ricky's own local server (127.0.0.1:7777); never sends code anywhere.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const { execFile } = require('child_process');

const HOME = os.homedir();
const PANEL = path.join(HOME, '.wibblet', 'panel.json');
const FUN = path.join(HOME, '.local', 'bin', 'fun');
const TEST_RE = /\b(test|tests|pytest|jest|vitest|mocha|unittest|spec|flutter test|go test|cargo test|npm t)\b/i;
const FACES = {
  happy: '(◕‿◕)', wow: '(°o°)', party: '\\(^o^)/', dance: '┏(・o・)┛', sad: '(╥﹏╥)', focus: '(•̀ᴗ•́)و', sleep: '(-_-) zZ',
};

let item, panel = null, errors = 0, reactUntil = 0, reaction = null, lastCommit = null;

function readPanel() {
  try { panel = JSON.parse(fs.readFileSync(PANEL, 'utf8')); } catch (e) { panel = null; }
}

function render() {
  const now = Date.now();
  if (reaction && now < reactUntil) {
    item.text = `${FACES[reaction.face]} ${reaction.text}`;
    item.backgroundColor = reaction.bad ? new vscode.ThemeColor('statusBarItem.errorBackground')
      : new vscode.ThemeColor('statusBarItem.warningBackground');
    return;
  }
  reaction = null;
  item.backgroundColor = undefined;
  let face = errors > 0 ? 'wow' : 'happy';
  if (panel && panel.mood === 'focus') face = 'focus';
  let tail = 'Wibblet';
  if (panel) {
    const done = panel.quests.filter(q => q.done).length;
    tail = `${panel.name || 'Wibblet'} Lv ${panel.level} ⭐${done}/${panel.quests.length}`;
  }
  item.text = `${FACES[face]} ${tail}${errors ? ` · ${errors} 🐛` : ''}`;
  item.tooltip = new vscode.MarkdownString(panel
    ? `**💙 ${panel.name}** · Level ${panel.level} ${panel.rank}\n\n${panel.into}/${panel.need} XP · 🔥 ${panel.streak} day streak\n\n` +
      panel.quests.map(q => `${q.done ? '✅' : q.icon} ${q.name}`).join('\n\n') + '\n\n_Click for the menu_'
    : 'Wibblet · click for menu');
}

function react(face, text, secs = 5, bad = false, desktop = null) {
  reaction = { face, text, bad };
  reactUntil = Date.now() + secs * 1000;
  render();
  setTimeout(render, secs * 1000 + 50);
  if (desktop && vscode.workspace.getConfiguration('ricky').get('desktopReactions')) {
    let token = '';
    try { token = fs.readFileSync(path.join(os.homedir(), '.wibblet', 'secrets', 'api.token'), 'utf8').trim(); } catch (e) {}
    const req = http.request({ host: '127.0.0.1', port: 7777, method: 'POST', path: `/api/react/${desktop}`,
                               timeout: 1500, headers: { 'X-Wibblet-Token': token } });
    req.on('error', () => {});
    req.end();
  }
}

function countErrors() {
  let n = 0;
  for (const [, diags] of vscode.languages.getDiagnostics())
    n += diags.filter(d => d.severity === vscode.DiagnosticSeverity.Error).length;
  return n;
}

function onDiagnostics() {
  const n = countErrors();
  if (n > errors && n - errors >= 1 && Date.now() > reactUntil)
    react('wow', n === 1 ? `${who()} gasps: an error!` : `${who()} gasps: ${n} errors!`, 3, true);
  else if (n === 0 && errors > 0)
    react('party', 'All clean! No errors ✨', 4);
  errors = n;
  render();
}

function testDone(ok, label) {
  if (ok) react('party', `Tests passed! 🎉 ${label}`, 6, false, 'test_pass');
  else react('sad', 'Tests failed... you got this 💪', 6, true, 'test_fail');
}

function watchGit(context) {
  const ext = vscode.extensions.getExtension('vscode.git');
  if (!ext) return;
  const hook = (api) => {
    const watchRepo = (repo) => {
      let head = repo.state.HEAD && repo.state.HEAD.commit;
      context.subscriptions.push(repo.state.onDidChange(() => {
        const now = repo.state.HEAD && repo.state.HEAD.commit;
        if (now && head && now !== head && now !== lastCommit) {
          lastCommit = now;
          react('dance', `Commit! ${who()} is dancing 🕺`, 6, false, 'commit');
        }
        head = now;
      }));
    };
    api.repositories.forEach(watchRepo);
    context.subscriptions.push(api.onDidOpenRepository(watchRepo));
  };
  const go = () => { try { hook(ext.exports.getAPI(1)); } catch (e) { /* git not ready */ } };
  ext.isActive ? go() : ext.activate().then(go, () => {});
}

function activate(context) {
  item = vscode.window.createStatusBarItem('ricky.buddy', vscode.StatusBarAlignment.Left, -100);
  item.name = 'Wibblet Buddy';
  item.command = 'ricky.menu';
  item.show();
  context.subscriptions.push(item);
  readPanel();
  errors = countErrors();
  render();
  const timer = setInterval(() => { readPanel(); render(); }, 5000);
  context.subscriptions.push({ dispose: () => clearInterval(timer) });

  context.subscriptions.push(vscode.languages.onDidChangeDiagnostics(() => {
    clearTimeout(onDiagnostics.t);
    onDiagnostics.t = setTimeout(onDiagnostics, 800); // let the linter settle
  }));
  if (vscode.window.onDidEndTerminalShellExecution) {
    context.subscriptions.push(vscode.window.onDidEndTerminalShellExecution(e => {
      const cmd = (e.execution.commandLine && e.execution.commandLine.value) || '';
      if (TEST_RE.test(cmd) && e.exitCode !== undefined) testDone(e.exitCode === 0, '');
    }));
  }
  context.subscriptions.push(vscode.tasks.onDidEndTaskProcess(e => {
    const t = e.execution.task;
    if (t.group === vscode.TaskGroup.Test || TEST_RE.test(t.name)) testDone(e.exitCode === 0, t.name);
  }));
  watchGit(context);

  const fun = (...args) => execFile(FUN, args, () => {});
  context.subscriptions.push(
    vscode.commands.registerCommand('ricky.chat', () => fun('chat')),
    vscode.commands.registerCommand('ricky.focus', () => { fun('focus'); react('focus', 'Focus mode! 🎯', 4); }),
    vscode.commands.registerCommand('ricky.menu', async () => {
      const pick = await vscode.window.showQuickPick([
        { label: `💬 Chat with ${who()}`, id: 'chat' },
        { label: '🎯 Start / stop a 25 min focus', id: 'focus' },
        { label: '📖 The story so far', id: 'story' },
        { label: '🎨 Use the Wibblet Land Dark theme', id: 'theme' },
        { label: '🏠 Open the Wibblet start page', id: 'page' },
      ], { placeHolder: `What should ${who()} do? 💙` });
      if (!pick) return;
      if (pick.id === 'theme')
        return vscode.workspace.getConfiguration('workbench').update('colorTheme', 'Wibblet Land Dark', vscode.ConfigurationTarget.Global);
      if (pick.id === 'page') return vscode.env.openExternal(vscode.Uri.parse('http://127.0.0.1:7777'));
      if (pick.id === 'focus') return vscode.commands.executeCommand('ricky.focus');
      fun(pick.id);
    }),
  );
  setTimeout(() => react('party', `Hi! ${who()} is here 💙`, 4), 1500);
}

function deactivate() {}

module.exports = { activate, deactivate };
