// Relays messages from the page toolbar (content script) to the native LinForm helper.
const ALLOWED = new Set(['status', 'list', 'get', 'add_custom', 'remove_custom']);
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg && msg.lfBlocked && sender.id === chrome.runtime.id && sender.tab) {
    const tabId = sender.tab.id;
    chrome.action.setBadgeText({ tabId, text: '!' }); chrome.action.setBadgeBackgroundColor({ tabId, color: '#dc2626' });
    chrome.action.setTitle({ tabId, title: 'LinForm: the page toolbar is hidden here by a blocker — click this icon to fill instead' });
    return false;
  }
  if (!msg || !msg.linform || sender.id !== chrome.runtime.id || !ALLOWED.has(msg.linform.cmd)) return false;
  chrome.runtime.sendNativeMessage('com.linform.host', msg.linform, r => {
    const e = chrome.runtime.lastError;
    sendResponse(e ? { ok: false, error: 'LinForm helper not reachable — run install.sh and restart the browser.' } : r);
  });
  return true;                               // async response
});

chrome.commands.onCommand.addListener(cmd => {
  if (cmd === 'fill-page') {
    chrome.tabs.query({ active: true, currentWindow: true }, tabs => { if (tabs[0]) chrome.tabs.sendMessage(tabs[0].id, { lfFill: true }, () => void chrome.runtime.lastError); });
    return;
  }
  if (cmd !== 'toggle-toolbar') return;
  chrome.storage.local.get('barOn', ({ barOn = true }) => chrome.storage.local.set({ barOn: !barOn }));
});

