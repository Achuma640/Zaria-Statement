/**
 * Zaria notices: receives a notice from the Estate tab, adds it to the "Notices" tab (NOT approved),
 * and emails the committee a one-tap Approve / Reject link.
 * Setup: script.google.com > New project (separate from the receipt uploader) > paste this file > set COMMITTEE > Deploy > New deployment >
 * type "Web app", Execute as "Me", Who has access "Anyone" > copy the web app URL.
 */
const COMMITTEE = 'andy.chuma@gmail.com';   // comma-separated committee emails that receive notices
const TAB = 'Notices';
const SHEET_ID = '1E9q6ot6hEpbIsJujR72FJ24i1eZcH5SWNAk930pMRfY';

function doPost(e) {
  const p = e.parameter || {};
  if (p['form-name'] === 'subscribe') {
    const ss = SpreadsheetApp.openById(SHEET_ID).getSheetByName('Subscribers');
    const em = String(p.email || '').trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(em)) return ContentService.createTextOutput('bad');
    const em2 = String(p.email2 || '').trim();
    const ok2 = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(em2);
    ss.appendRow([new Date(), String(p.plot || ''), p.name || '', em, p.phone || '', 'Agreed to estate emails', ok2 ? em2 : '']);
    return ContentService.createTextOutput('ok');
  }
  if (p['form-name'] === 'lookup') {
    // Usage log: when someone opens the app ("visit") or looks up a plot ("lookup"). Plot number only, never a phone number.
    const ss = SpreadsheetApp.openById(SHEET_ID);
    let ls = ss.getSheetByName('Lookups');
    if (!ls) { ls = ss.insertSheet('Lookups'); ls.appendRow(['Time', 'Type', 'Plot', 'Device', 'Time zone']); ls.setFrozenRows(1); }
    if (!ls.getRange('E1').getValue()) ls.getRange('E1').setValue('Time zone');
    const t = String(p.type) === 'visit' ? 'visit' : 'lookup';
    const pl = t === 'lookup' ? String(p.plot || '').replace(/[^0-9\-]/g, '').slice(0, 7) : '';
    const tz = String(p.tz || '').replace(/[^A-Za-z0-9_\/+\-]/g, '').slice(0, 40);   // e.g. Africa/Nairobi: a country hint only, no location asked
    ls.appendRow([new Date(), t, pl, String(p.device || '').slice(0, 20), tz]);
    return ContentService.createTextOutput('ok');
  }
  if (p['form-name'] === 'rsvp') {
    // Estate party RSVP: one row per submission (the latest row for a plot is its current answer).
    const ss = SpreadsheetApp.openById(SHEET_ID);
    let rs = ss.getSheetByName('Party RSVP');
    if (!rs) { rs = ss.insertSheet('Party RSVP'); rs.appendRow(['Time', 'Plot', 'Name', 'Phone', 'Adults', 'Children', 'Total people', 'Email']); rs.setFrozenRows(1); }
    const pl = String(p.plot || '').replace(/[^0-9\-]/g, '').slice(0, 7);
    const ad = Math.max(0, Math.min(30, parseInt(p.adults, 10) || 0)), ch = Math.max(0, Math.min(30, parseInt(p.kids, 10) || 0));
    if (!pl || ad + ch === 0) return ContentService.createTextOutput('bad');
    const ph = String(p.phone || '').replace(/[^0-9+ ]/g, '').slice(0, 16);
    if (!rs.getRange('H1').getValue()) rs.getRange('H1').setValue('Email');
    const em = String(p.email || '').trim().slice(0, 80), emOk = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(em);
    rs.appendRow([new Date(), pl, String(p.name || '').slice(0, 60), ph, ad, ch, ad + ch, emOk ? em : '']);
    return ContentService.createTextOutput('ok');
  }
  if (p['form-name'] === 'vote') {
    const vs = SpreadsheetApp.openById(SHEET_ID).getSheetByName('WorkerVotes');
    if (p.id && p.plot) vs.appendRow([new Date(), String(p.id), String(p.plot), String(p.dir) === '-1' ? -1 : 1]);
    return ContentService.createTextOutput('ok');
  }
  if (p['form-name'] === 'worker') {
    const ws = SpreadsheetApp.openById(SHEET_ID).getSheetByName('Workers');
    if (!p.wname || !p.trade) return ContentService.createTextOutput('bad');
    const tk = Utilities.getUuid().replace(/-/g, '').slice(0, 20);
    const nm = ws.getRange(1, 3, ws.getMaxRows(), 1).getValues();
    let wr = 2; while (wr <= nm.length && String(nm[wr - 1][0]).trim() !== '') wr++;
    if (wr > ws.getMaxRows()) ws.insertRowsAfter(ws.getMaxRows(), 20);
    ws.getRange(wr, 4).setNumberFormat('@');
    let ph = String(p.wphone || '').replace(/[^0-9]/g, '');
    if (ph.indexOf('254') === 0 && ph.length === 12) ph = '0' + ph.slice(3); else if (ph.length === 9) ph = '0' + ph;
    ws.getRange(wr, 1, 1, 9).setValues([[false, p.trade, p.wname, ph, p.note || '', p.plot || '', tk, 'Pending', p.name || '']]);
    const wl = function (a) { return ScriptApp.getService().getUrl() + '?a=' + a + '&t=' + tk; };
    try { MailApp.sendEmail(COMMITTEE, 'Zaria worker to approve: ' + p.wname + ' (' + p.trade + ')',
      'New worker recommendation\n\nTrade: ' + p.trade + '\nName: ' + p.wname + '\nPhone: ' + (p.wphone || '') + '\nNote: ' + (p.note || '') +
      '\nRecommended by plot ' + (p.plot || '') + ' ' + (p.name || '') + '\n\nAPPROVE (shows to residents): ' + wl('approve') + '\n\nREJECT: ' + wl('reject')); }
    catch (err) { ws.getRange(wr, 10).setValue('Email failed: ' + err); }
    return ContentService.createTextOutput('ok');
  }
  // Safety: ignore any post with no notice content (stops blank notices from unknown form types)
  if (!p.kind && !p.date && !p.details && !p.where) return ContentService.createTextOutput('bad');
  const sh = SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB);
  const token = Utilities.getUuid().replace(/-/g, '').slice(0, 20);
  const who = [p.name, p.phone, p.email].filter(String).join(' | ');
  const note = [p.guests ? 'Expected guests: ' + p.guests + '.' : '', p.details || ''].join(' ').trim();
  const title = p.kind || 'Notice';
  const when = p.date ? new Date(p.date + 'T00:00:00') : '';
  // first free row, judged by the Title column (the Approved column holds ready-made tick boxes)
  const titles = sh.getRange(1, 5, sh.getMaxRows(), 1).getValues();
  let r = 2; while (r <= titles.length && String(titles[r - 1][0]).trim() !== '') r++;
  if (r > sh.getMaxRows()) sh.insertRowsAfter(sh.getMaxRows(), 20);
  sh.getRange(r, 1, 1, 10).setValues([[false, when, p.start || '', p.where || '', title, p.contact || '', note, who, token, 'Pending']]);
  const url = ScriptApp.getService().getUrl();
  const link = function (a) { return url + '?a=' + a + '&t=' + token; };
  const body = 'New notice from the Estate tab\n\n' +
    'Type: ' + title + '\nDate: ' + (p.date || '') + '\nStart: ' + (p.start || '') + '\nWhere: ' + (p.where || '') +
    '\nPlot: ' + (p.contact || '') + '\nGuests: ' + (p.guests || '') + '\nDetails: ' + (p.details || '') +
    '\nFrom: ' + who + '\n\nAPPROVE (shows to residents): ' + link('approve') +
    '\n\nREJECT: ' + link('reject') + '\n\nIt appears in the app at the next update, within about 30 minutes of approval.';
  try { MailApp.sendEmail(COMMITTEE, 'Zaria notice to approve: ' + title + ' ' + (p.date || ''), body); } catch (err) { sh.getRange(r, 11).setValue('Email failed: ' + err); }
  return ContentService.createTextOutput('ok');
}


/** Ask GitHub to rebuild the Zaria site now (so an approval shows up in a minute or two instead of waiting for the timer).
 *  Needs the script property GH_TOKEN: a fine-grained GitHub token for Achuma640/Zaria-Statement with "Actions: Read and write".
 *  Never throws: if the token is missing or GitHub is down, the approval itself still works and the site updates at the next rebuild. */
function kickRebuild_() {
  try {
    const tok = PropertiesService.getScriptProperties().getProperty('GH_TOKEN');
    if (!tok) return false;
    const cache = CacheService.getScriptCache();
    if (cache.get('kick')) return true;            // one rebuild per minute is plenty
    cache.put('kick', '1', 60);
    const r = UrlFetchApp.fetch('https://api.github.com/repos/Achuma640/zaria-statement/actions/workflows/415831276/dispatches', {
      method: 'post', contentType: 'application/json', muteHttpExceptions: true,
      headers: { Authorization: 'Bearer ' + tok, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
      payload: JSON.stringify({ ref: 'main' }) });
    return r.getResponseCode() === 204;
  } catch (err) { return false; }
}
/** Optional: add an installable "On edit" trigger for this function (Triggers > Add trigger > onSheetEdit > From spreadsheet > On edit)
 *  so that editing the Workers or Notices tab by hand also starts a rebuild. */
function onSheetEdit(e) {
  try { const n = e.range.getSheet().getName(); if (n === 'Workers' || n === 'Notices') kickRebuild_(); } catch (err) {}
}

function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function codeOk_(c) { const k = PropertiesService.getScriptProperties().getProperty('APPROVE_CODE'); return !!k && String(c || '') === k; }

function doGet(e) {
  const a = (e.parameter || {}).a, t = (e.parameter || {}).t;
  const sh = SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB);
  // Committee approval page: list pending notices / approve or reject one. Needs the APPROVE_CODE script property.
  if (a === 'list' || a === 'set') {
    if (!codeOk_((e.parameter || {}).code)) return json_({ ok: false, error: 'code' });
    if (a === 'list') {
      const v = sh.getRange(1, 1, sh.getLastRow(), 10).getDisplayValues(), out = [];
      for (let i = 1; i < v.length; i++) if (v[i][4]) out.push({ row: i + 1, approved: v[i][0] === 'TRUE', date: v[i][1], time: v[i][2], where: v[i][3], title: v[i][4], plot: v[i][5], note: v[i][6], by: v[i][7], status: v[i][9] });
      return json_({ ok: true, rows: out.reverse() });
    }
    const row = parseInt(e.parameter.r, 10), act = e.parameter.v;
    if (!(row >= 2) || String(sh.getRange(row, 5).getValue()).trim() === '') return json_({ ok: false, error: 'row' });
    sh.getRange(row, 1).setValue(act === 'approve'); sh.getRange(row, 10).setValue(act === 'approve' ? 'Approved' : 'Rejected');
    kickRebuild_();
    return json_({ ok: true });
  }
  const wsh = SpreadsheetApp.openById(SHEET_ID).getSheetByName('Workers');
  if (t && wsh && wsh.getLastRow() > 1) {
    const wt = wsh.getRange(1, 7, wsh.getLastRow(), 1).getValues().map(function (r) { return String(r[0]); }), wi = wt.indexOf(t);
    if (wi >= 1) {
      if (a === 'approve') { wsh.getRange(wi + 1, 1).setValue(true); wsh.getRange(wi + 1, 8).setValue('Approved'); }
      else if (a === 'reject') { wsh.getRange(wi + 1, 1).setValue(false); wsh.getRange(wi + 1, 8).setValue('Rejected'); }
      else return HtmlService.createHtmlOutput('<p>Unknown action.</p>');
      kickRebuild_();
      return HtmlService.createHtmlOutput('<p style="font:20px sans-serif">' + (a === 'approve' ? 'Approved. It will be listed in the Zaria app within a few minutes.' : 'Rejected. It will not be listed.') + '</p>');
    }
  }
  const tokens = sh.getRange(1, 9, sh.getLastRow(), 1).getValues().map(function (r) { return String(r[0]); });
  const i = t ? tokens.indexOf(t) : -1;
  if (i < 1) return HtmlService.createHtmlOutput('<p>Link not found or already used.</p>');
  const row = i + 1;
  if (a === 'approve') { sh.getRange(row, 1).setValue(true); sh.getRange(row, 10).setValue('Approved'); }
  else if (a === 'reject') { sh.getRange(row, 1).setValue(false); sh.getRange(row, 10).setValue('Rejected'); }
  else return HtmlService.createHtmlOutput('<p>Unknown action.</p>');
  kickRebuild_();
  return HtmlService.createHtmlOutput('<p style="font:20px sans-serif">' + (a === 'approve' ?
    'Approved. It will show in the Zaria app within a few minutes.' : 'Rejected. It will not be shown.') + '</p>');
}

/** Run this once from the editor (select "authorize" in the toolbar, then Run) so Google asks for permission to send email. */
function authorize() {
  MailApp.sendEmail(COMMITTEE, 'Zaria notices script authorised', 'The notice approval emails will now be sent.');
  SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB).getRange(1, 1).getValue();
  UrlFetchApp.fetch('https://api.github.com/zen', { muteHttpExceptions: true });   // lets Google ask for permission to call GitHub
  CacheService.getScriptCache();
}
