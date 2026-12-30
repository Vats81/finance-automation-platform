/**
 * Finverlo mail connector: the AI Growth Center's hands in your own Gmail and Google Calendar.
 *
 * 1. In the mailbox that should send, open script.google.com -> New project. Paste this file in.
 * 2. Project Settings -> Script properties: add OUTREACH_KEY (the same value as on the server).
 * 3. Run test(). It emails a sample to you only.
 * 4. Run install(). It then checks in every 30 minutes. Run stop() to turn it off.
 *
 * Whether anything is sent, how many, when and in what words is all decided in Finverlo:
 * Admin -> Growth Center. By default nothing is sent until you turn the Outreach Agent on and choose
 * a sending mode there.
 */
const API = 'https://finance-automation-platform-1.onrender.com/api/v1/internal/outreach';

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
  return code === 204 || code === 202 ? null : JSON.parse(response.getContentText());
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

function account() {
  return Session.getEffectiveUser().getEmail().toLowerCase();
}

/** Sends a sample email to YOU. Nothing goes to anyone else and nothing is marked. */
function test() {
  wake();
  const sample = call('get', '/preview');
  if (!sample.length) {
    Logger.log('Connected. There is no active email template to sample.');
    return;
  }
  GmailApp.sendEmail(account(), '[SAMPLE] ' + sample[0].subject, sample[0].body, { name: sample[0].sender_name });
  Logger.log('Connected. A sample was sent to ' + account());
}

function install() {
  stop();
  ScriptApp.newTrigger('run').timeBased().everyMinutes(30).create();
  Logger.log('The connector will check in every 30 minutes, as ' + account());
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
    calendar();
  } finally {
    lock.releaseLock();
  }
}

function send() {
  const batch = call('post', '/batch', { account: account() });
  batch.forEach(email => {
    const result = { id: email.id, kind: email.kind, outcome: 'sent' };
    try {
      const earlier = GmailApp.search('to:' + email.to, 0, 1);
      if (email.kind === 'first' && earlier.length) {
        result.outcome = 'already_written';
      } else if (MailApp.getRemainingDailyQuota() < 1) {
        result.outcome = 'failed';
        result.error = 'Gmail daily limit reached';
      } else if (email.kind === 'reply' && GmailApp.search('from:' + email.to, 0, 1).length) {
        // answer inside their conversation, to them only
        const thread = GmailApp.search('from:' + email.to, 0, 1)[0];
        const theirs = thread.getMessages().filter(m => m.getFrom().toLowerCase().indexOf(email.to) >= 0);
        theirs[theirs.length - 1].reply(email.body, { name: email.sender_name });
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

/** Passes replies and bounces from the people written to back to Finverlo, which reads and sorts them. */
function checkInbox() {
  const addresses = call('get', '/awaiting-reply');
  const found = { messages: [], bounced: [] };
  // search in groups, to stay well inside Gmail's daily limits
  for (let start = 0; start < addresses.length; start += 25) {
    const group = addresses.slice(start, start + 25);
    GmailApp.search('from:(' + group.join(' OR ') + ') newer_than:14d', 0, 50).forEach(thread => {
      thread.getMessages().forEach(message => {
        const from = message.getFrom().toLowerCase();
        const sender = group.find(a => from.indexOf('<' + a + '>') >= 0 || from === a);
        if (sender && found.messages.length < 200) {
          found.messages.push({
            sender: sender,
            subject: message.getSubject().slice(0, 500),
            text: message.getPlainBody().slice(0, 20000),
            id: message.getId(),
          });
        }
      });
    });
    GmailApp.search('from:mailer-daemon newer_than:7d {' + group.map(a => '"' + a + '"').join(' ') + '}', 0, 50)
      .forEach(thread => {
        const text = thread.getMessages().map(m => m.getPlainBody()).join('\n').toLowerCase();
        group.filter(a => text.indexOf(a) >= 0).forEach(a => found.bounced.push(a));
      });
  }
  if (found.messages.length || found.bounced.length) call('post', '/inbox', found);
}

/** Creates the demonstrations you approved, and invites the prospect. */
function calendar() {
  call('get', '/calendar').forEach(event => {
    const result = { id: event.id, ok: true };
    try {
      if (event.account_domain && !account().endsWith('@' + event.account_domain.replace(/^@/, ''))) return;
      CalendarApp.getDefaultCalendar().createEvent(event.title, new Date(event.start), new Date(event.end), {
        guests: event.guest,
        sendInvites: true,
      });
    } catch (error) {
      result.ok = false;
      result.error = String(error).slice(0, 300);
    }
    call('post', '/calendar', result);
  });
}
