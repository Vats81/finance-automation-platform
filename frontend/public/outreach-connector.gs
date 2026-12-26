/**
 * Finverlo outreach connector: sends the outreach agent's daily batch from your own Gmail.
 *
 * 1. script.google.com -> New project. Paste this file in.
 * 2. Project Settings -> Script properties: add OUTREACH_KEY (the same value as on the server).
 * 3. Run test(). It emails a sample to you only.
 * 4. Run install(). It then runs every morning. Run stop() to turn it off.
 *
 * Switching the agent on and off, the daily limit and the wording are all in Finverlo: Admin -> Outreach agent.
 */
const API = 'https://finance-automation-platform-1.onrender.com/api/v1/internal/outreach';
const OPT_OUT = /\b(no thanks|not interested|unsubscribe|remove me|stop (emailing|mailing|sending))\b/i;

function call(method, path, body) {
  const key = PropertiesService.getScriptProperties().getProperty('OUTREACH_KEY');
  if (!key) throw new Error('Add OUTREACH_KEY under Project Settings -> Script properties.');
  const options = { method: method, headers: { 'X-Outreach-Key': key }, muteHttpExceptions: true };
  if (body) {
    options.contentType = 'application/json';
    options.payload = JSON.stringify(body);
  }
  const response = UrlFetchApp.fetch(API + path, options);
  const code = response.getResponseCode();
  if (code >= 300) throw new Error(path + ' answered ' + code);
  return code === 204 ? null : JSON.parse(response.getContentText());
}

/** A free server sleeps when idle, so wake it before doing anything that matters. */
function wake() {
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      if (UrlFetchApp.fetch(API.replace('/api/v1/internal/outreach', '/health')).getResponseCode() === 200) return;
    } catch (error) {
      Utilities.sleep(20000);
    }
  }
}

/** Sends a sample of today's first email to YOU. Nothing goes to anyone else and nothing is marked. */
function test() {
  wake();
  const batch = call('get', '/preview');
  if (!batch.length) {
    Logger.log('Connected. Nobody is waiting to be written to: import prospects in Admin -> Outreach agent.');
    return;
  }
  const me = Session.getEffectiveUser().getEmail();
  GmailApp.sendEmail(me, '[SAMPLE for ' + batch[0].to + '] ' + batch[0].subject, batch[0].body,
    { name: batch[0].sender_name });
  Logger.log('Connected. A sample was sent to ' + me);
}

function install() {
  stop();
  ScriptApp.newTrigger('run').timeBased().everyDays(1).atHour(7).inTimezone('Asia/Kolkata').create();
  Logger.log('The connector will run every morning around 7 AM India time.');
}

function stop() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
}

function run() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return; // never two runs at once
  try {
    wake();
    checkInbox(); // first, so nobody who has answered gets a follow-up
    send();
  } finally {
    lock.releaseLock();
  }
}

function send() {
  const batch = call('post', '/batch');
  batch.forEach(email => {
    const result = { id: email.id, kind: email.kind, outcome: 'sent' };
    try {
      if (email.kind === 'first' && GmailApp.search('to:' + email.to, 0, 1).length) {
        result.outcome = 'already_written';
      } else if (MailApp.getRemainingDailyQuota() < 1) {
        result.outcome = 'failed';
        result.error = 'Gmail daily limit reached';
      } else {
        GmailApp.sendEmail(email.to, email.subject, email.body, { name: email.sender_name });
      }
    } catch (error) {
      result.outcome = 'failed';
      result.error = String(error).slice(0, 300);
    }
    call('post', '/report', result); // one at a time, so a crash loses at most one report
    Utilities.sleep(8000);
  });
  Logger.log('Handled ' + batch.length);
}

/** Reports who replied, asked to stop, or bounced. */
function checkInbox() {
  const found = { replied: [], opted_out: [], bounced: [] };
  call('get', '/awaiting-reply').forEach(address => {
    const threads = GmailApp.search('from:' + address + ' newer_than:90d', 0, 3);
    if (threads.length) {
      const theirs = [];
      threads.forEach(t => t.getMessages().forEach(m => {
        if (m.getFrom().toLowerCase().indexOf(address) >= 0) theirs.push(ownWords(m.getPlainBody()));
      }));
      if (theirs.length) {
        (theirs.some(text => OPT_OUT.test(text)) ? found.opted_out : found.replied).push(address);
        return;
      }
    }
    if (GmailApp.search('from:mailer-daemon "' + address + '" newer_than:30d', 0, 1).length) {
      found.bounced.push(address);
    }
  });
  if (found.replied.length || found.opted_out.length || found.bounced.length) call('post', '/inbox', found);
}

/** The part of a reply the person typed: our quoted email says "no thanks" itself. */
function ownWords(body) {
  return body.split(/\n\s*(On [\s\S]{0,200}?wrote:|-----\s*Original|From: |Not interested\? Reply)/)[0]
    .split('\n').filter(line => line.trim().charAt(0) !== '>').join('\n');
}
