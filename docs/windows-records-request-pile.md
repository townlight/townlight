# Townlight Records request pile

**In Windows 1.13.0.3, desktop build 1.13.0-3. Not in Windows 1.13.0.2.**

The Microsoft 365 and Google mailbox sign-in screens are in Windows 1.13.0.3; no real Microsoft 365 or Google mailbox has been tried yet. After a restore, Townlight keeps the website connection off until a person turns it on (see [After a restore from a backup](#after-a-restore-from-a-backup)).

The request pile puts many open-records requests in one list. It shows what is due first, what repeats, and what needs a person to look at. Many requests arrive at once. Some come from people. Some come from automated tools. The pile handles both.

Open **Records Requests**, then choose the **Request pile** tab. Townlight suggests. You decide.

## What it is for

- Put many requests in one list.
- Count a due date for each request and list what is due first.
- Suggest requests that belong together.
- Suggest marks for requests that are too vague, ask for records the town does not keep, or need a person to read.

The pile reads requests from email files, a list, or a mailbox. It uses no AI unless your town turns it on. See [Find repeats with a local AI](#find-repeats-with-a-local-ai).

## First visit and the state law

On your first visit, the page says **Choose your state's law**. Pick the law your town follows:

- **Colorado Open Records Act** — Colorado, 3 working days. Law: C.R.S. 24-72-203(3)(b). The note says "The law presumes three working days is reasonable."
- **Massachusetts public records** — Massachusetts, 10 business days. Law: M.G.L. c. 66 s. 10. The note says "A Saturday request counts on the next business day."
- **My state is not in this list** — "Go on with no law. You set each due date by hand." Townlight will not count due dates. Each request says "No due date yet" until you set a date.

Choose one card, then choose **Save choice**. Each law card links to the law text.

Until you save a choice, the **Add requests** button is disabled. Its hint says "Choose your state's law first."

You can change the law later in **Settings**.

## Add requests

Choose **Add requests**. The page heading is **Add requests**. The help line says "Choose email files or a list, or read new messages from the mailbox. Townlight adds requests to the pile and sends nothing."

Choose **Back to the list** to return to the request list.

### Choose files

The **Choose files** box says: "Email messages (.eml), lists (.csv, .xlsx), text (.txt), pictures (.png, .jpg, .tif), or PDF (.pdf). You can choose several at once."

- `.eml` is a saved email message. Save emails from your mail program as `.eml` files and add them here.
- `.csv` and `.xlsx` are list files.
- `.txt` is plain text. Pictures are `.png`, `.jpg`, and `.tif`. PDF files are `.pdf`.

Townlight reads at most **200 files or 24 MB at a time**. Each go has its own preview.

- One file over 24 MB is left out. The screen says: "<file> is over 24 MB and was left out. Townlight reads at most 24 MB for one file."
- If you choose more than 200 files, or more than 24 MB in all, the screen says: "You chose N files (X MB). Townlight reads at most 200 files or 24 MB at a time. It will do this in N goes, each with its own preview."
- Choose **Read the first N files (go 1 of 2)** to start the first go. Later buttons say **Read the next N files**.
- After you add or discard a preview, Townlight starts the next go.

While Townlight reads, it says "Reading file 1 of N…" and then "Reading requests…".

### Read the mailbox

The **Read the mailbox** box says: "Townlight reads new messages only. It never moves, marks, answers, or deletes mail."

If a mailbox login is saved, the box shows it: "Mailbox: <username> on <host> (<folder>)" for another mail server, or "Mailbox: <address> with Microsoft 365 (<folder>)" or "Mailbox: <address> with Google (<folder>)" for a sign-in. If none is saved, it says "No mailbox login is set up yet. Open Settings to add it."

Choose **Read the mailbox**. Townlight reads new messages only.

To set up the mailbox, open **Settings** and find **Mailbox login**.

Choose the mail service:

- **Microsoft 365** — sign in through your web browser for a Microsoft 365 mailbox. Read [Microsoft 365 sign-in steps](records-mail-sign-in-microsoft-365.md) for the steps your administrator does.
- **Google** — sign in through your web browser for a Google Workspace mailbox. Read [Google Workspace sign-in steps](records-mail-sign-in-google-workspace.md) for the steps your administrator does.
- **Other mail server** — fill in **Mail server host**, **Port**, **Username**, **Folder**, and **Password**. The default port is 993. The default folder is INBOX.
  - Choose **Save mailbox login**.
  - Microsoft 365 does not allow a password login here. Google needs an app password. You can also save the emails as `.eml` files and add them here.
  - If you change the mail server, port, or username, enter the password again before you save.
  - Leave the password blank to keep the saved password. This works only when the mail server, port, and username are the same.
  - Townlight never shows the saved password.
  - Choose **Forget login** to forget the login only. The message says "Mailbox login forgotten. No mail was changed."

#### Sign in with Microsoft 365 or Google

Townlight reads new messages only. It never moves, marks, answers, or deletes mail. Microsoft and Google will also not let it: the permission is for reading only (`Mail.Read` for Microsoft 365, `gmail.readonly` for Google).

- **Microsoft 365**: enter **Application (client) ID**, **Directory (tenant) ID**, and **Mailbox address**. The folder starts as `Inbox`. You can choose the date **Read mail that arrived on or after**. Choose **Sign in with Microsoft**.
  - Tick **This is a shared mailbox that I open with my own account** only for a shared mailbox you open with your own account. Then Microsoft lets this sign-in read every mailbox you can open. Townlight reads only the one above. Safer: use an account that is only for records requests.
- **Google**: enter **Client ID**, **Client secret (only if Google shows one)**, and **Mailbox address**. The folder starts as `Inbox`. You can choose the date **Read mail that arrived on or after**. Choose **Sign in with Google**.
  - Leave the client secret empty to keep the saved one when the client ID is the same.
- Your web browser opens the official Microsoft or Google sign-in page. Townlight only opens `https://login.microsoftonline.com/` or `https://accounts.google.com/`.
- The screen says "Your web browser is open. Sign in there, then come back here. This stops after 10 minutes." Choose **Cancel** to stop.
- The browser page says "You can close this page and go back to Townlight." when the sign-in is done. The screen then shows who signed in and **Use this mailbox**.
- Choose **Use this mailbox** to save the sign-in. The screen says "Mailbox login saved. Townlight reads new messages only."
- The status line shows "Signed in with Microsoft as <address> since <date>." or "Signed in with Google as <address> since <date>.", the last read time, and the last problem.
- If a sign-in ends or has a problem, the status line shows the reason with **Sign in again**. Choose **Sign in again** to sign in once more with the saved details.
- Choose **Forget sign-in** to forget the sign-in on this PC. For Google, Townlight also tells Google to end the permission. For Microsoft 365, ask your administrator to delete the app registration.

On a shared staff PC, the screen says "Do the mailbox sign-in on the city host PC." and shows no sign-in button. Do the sign-in on the city host PC.

The status line shows the saved login, the last read time, and the last problem. It says "Mailbox login is saved." or "No mailbox login is saved." When it has not read yet, it says "Not read yet."

### The preview

The preview shows **Preview: <name>**. Under the heading, it shows the counts:

- rows read
- ready
- with a problem
- already here
- need a person to read (when there are any)
- left in the mailbox (for a mailbox read)

For a list file, the preview shows **Column names:** and the columns it found.

The help line says "Tick the rows to add. Clear a row to leave it out." Each row has a state:

- **Ready** — the row can be added. The box is ticked.
- **Problem** — the row cannot be added. The Note column says why, such as "This row has a problem."
- **Already here** — the row cannot be added. The Note column says "Already in the pile."
- **Needs reading** — the row can be added. The Note column says "A person must read this." The request then has the mark **A person must read this**. Read the file, then choose **I read the file** on that request.

A row with attachments lists them under the request text.

Use **Previous** and **Next** to move through the preview rows. The pager says "Rows X–Y of Z".

The main button says **Add N requests**. The number changes as you tick rows. Choose it to add the ticked rows to the pile. Townlight then says:

- "Added N requests."
- "N left out." when you cleared rows.
- "N already here." when some rows were already in the pile.
- "N had a problem." when some rows had a problem.
- "Townlight suggested N piles and N marks." when it made suggestions.
- One or two sentences about the due dates and the piles.
- "No message was sent."

Choose **Discard preview** to drop the preview. The message says "Import discarded. Nothing was added."

If no rows were found, the preview says "No requests were found. Check that the files have a list of requests or email messages."

## The list

The top of the list has four count tiles. Each tile is also a button. Choose a tile to show that list.

- **Open** — all open requests.
- **Overdue** — past the due date.
- **Due this week** — due today to Sunday.
- **Needs a look** — needs a check. This includes a mark "A person must read this", a guessed or unreadable received date, or no name.

Below the tiles are five filter buttons:

- **Due first** — all open requests. The earliest due date is first. Requests with no due date are last.
- **Repeats** — requests that Townlight put in a pile with other requests.
- **Too vague** — requests with a **Too vague** mark.
- **We do not keep this** — requests with a **We do not keep this** mark.
- **Answered** — requests that were answered, closed or not. The newest answer is first. Use it to find an answered request, for example to stop a copy.

When your town takes requests on its website, one more line stands above the list: "From the website since yesterday: 37 new. In 2 requests the person answered your question." Choose the second sentence to see these requests. Choose it again to go back.

Next to the filters, a note says "Townlight finds many repeats, but not all. Use search to look for more."

The search box says "Search requester, number, or text". Type in it, or choose **Search**. Choose **Clear search** to clear it.

The table has these columns:

- **Due** — "Overdue", "N days late", "Due today", "N days left", "No due date yet", or "Due <date>". The counted date is shown under the words.
- **Number** — the request number. Choose it to open the request.
- **Requester** — the person's name, or "No name". "Received date guessed" appears if the received date was guessed.
- **Request** — the start of the request text, or "No text".
- **Pile** — **Pile of N**, with **Same request** or **Same subject** (or the pile name). Choose it to open the pile. A dash shows when the request is not in a pile.
- **Marks** — the mark badges. A confirmed mark says "(confirmed)". A dash shows when there is no mark.

Choose a row to open the request. The number under a checked request says "Date checked".

Use **Previous** and **Next** to move through the pages. The pager says "Page X of Y". The heading says "Showing X–Y of Z".

If the list is empty, the screen says one of these:

- "No requests yet" — "Add requests from email files or a list to start the pile."
- "No requests match your search" — "Try another name, number, or word, or clear the search."
- "No requests in this view" — "Choose Due first to see all open requests, or add requests."

A note says "Townlight suggests marks and piles. A person decides each one."

## Due dates

Townlight counts a due date from the date the request arrived and the law you chose. The request shows the law, the day count, and a sentence that explains the count. The sentence names the received day, Day 1, any skipped days, and the counted date.

### Colorado Open Records Act

- **3 working days** (C.R.S. 24-72-203(3)(b)). The law presumes three working days is reasonable.
- Day 1 is the first working day after the receipt date (C.R.S. 2-4-108(1)).
- The law allows an extension of at most 7 working days, only for listed reasons, with a written finding inside the 3 days. The request pile does not make an extension. If you extend, set the date with **Another date**.

### Massachusetts public records

- **10 business days** (M.G.L. c. 66 s. 10; 950 CMR 32.03(3), 32.06(2)).
- Day 1 is the first business day after the receipt date.
- A request that arrives on a Saturday, Sunday, legal holiday, or a day the office is unexpectedly closed is received on the next business day.
- The law has an outside limit of 25 business days when the town answers in writing within 10 days. After that, the limit moves only by agreement or a supervisor's extension. When this applies, the request shows "Outside limit on <date>."

### Closed days, holidays, and other settings

Legal holidays come from C.R.S. 24-11-101 (Colorado) and M.G.L. c. 4 s. 7 cl. 18 (Massachusetts). A holiday that falls on a Sunday moves to Monday. Neither text moves a holiday that falls on a Saturday.

You can change three things in **Settings**:

- **Closed days** — "Add days the office is closed, one YYYY-MM-DD date per line." Townlight skips these days when it counts. Each skipped day shows on the request under **Days skipped**, with the reason.
- **After-hours time** — "Requests after this local time count as received on the next working day. Leave empty for none." Enter a time as HH:MM, such as 17:00.
- **Only open weekdays** — "Skip weekdays on which the office is never open when counting days." Tick the weekdays the office is open, Monday to Sunday.

When the law is silent, Townlight counts the earlier date. The after-hours time and only-open-weekdays settings can make the date later.

### A person checks each date

The due date says **Counted by Townlight** until a person checks it. On the request:

- Choose **The date is right** to accept the counted date. The message says "The counted date is saved as checked by a person." The badge changes to **Checked by a person**. The list shows "Date checked".
- Choose **Another date**, pick a date, then choose **Use another date**. The message says "Saved your date for this request."

When you save new settings, the screen says "Settings saved. Townlight counted due dates again and refreshed the suggestions." Townlight counts again every due date that no person has reviewed. It also refreshes the marks nobody has decided. If the law cannot be read, the screen says "Settings saved. Townlight did not count due dates. It refreshed the suggestions." The due dates stay as they were. If you choose no law, the screen says "Settings saved. No law is chosen, so Townlight removed the due dates that no person checked. It refreshed the suggestions."

If no law is chosen, the request says "No law is chosen. Set the due date by hand." and "No due date yet". For another state, choose **My state is not in this list** on first visit, or **No law — set due dates by hand** in **Settings**. Then set each date by hand.

The law can change. The town checks the rule. Each law card shows the law text and the date it was checked.

## Repeats and piles

Townlight suggests requests that belong together. It uses two labels, and never mixes them:

- **Same request** — "The same records, the same thing, the same period. One search answers all of them."
- **Same subject** — "The same thing, but a different ask or period."

Joining two different requests by mistake can give someone a wrong answer. When in doubt, Townlight does not join them.

Townlight finds copies, form letters, and requests with small changes in the wording. It does not find most repeats that people tell in their own words. Use search for those, or turn on the [local AI](#find-repeats-with-a-local-ai). Townlight does not join two requests when the house number, street, case number, name, board, period, or kind of record is different.

Your town records can help. One request can give a parcel, account, or case number. Another request can give the address. If a stored record holds both, Townlight can suggest one pile. The **Why:** line names that record. Open the record and check it. Townlight never names a record that belongs to one department. Such a record can only stop a match.

Open a pile by choosing **Pile of N** in the list, or a pile in the request details. The pile panel shows:

- the heading **Same request** or **Same subject** (or the pile name)
- the help text for that label
- a note: "Townlight suggests these requests belong together. You decide."
- each request in the pile, with its number, requester, due words, request text, and a **Why:** line

To decide:

- Tick **Take out** next to a request to leave it out of the pile.
- Choose **Yes, keep together** to keep the pile. The message says "Pile kept together." The note says "You said these requests belong together." Later, and for another clerk, it says "These requests belong together. A person decided this."
- Choose **No, separate** to say the requests are separate. The message says "Pile separated. These requests stay in the list." If you open such a pile again, the note says "These requests are separate. A person decided this."

A separate pile leaves the list. The requests stay in the request list.

A kept pile can get new requests later. The panel says "Townlight may suggest new requests for this pile later. You decide each one." When it finds some, it shows "N new requests may belong here" (or "1 new request may belong here") and "Townlight found new requests that may fit this pile. Decide only these." Tick **Take out** to leave one out, then choose **Yes, add them** or **No**.

- **Yes, add them** — "New requests added to this pile."
- **No** — "New requests were not added."

Dismissed piles leave the lists. They stay in the audit log.

## Find repeats with a local AI

This is **off** until a Townlight administrator turns it on. With it off, Townlight finds repeats with fixed rules and no AI.

The local AI reads the open requests and finds more people who ask for the same records in their own words. It has only this one job.

- It runs on the city computer. No request text leaves that computer.
- It only suggests piles, and it can be wrong. You confirm or dismiss each pile, the same as before.
- It sends nothing and answers nobody. It writes no letter and sets no date.
- Each pile it finds says "The local AI suggests this pile. Read the requests before you confirm it."

### Before you turn it on

- **Download:** two models, 7.2 GB in all, from ollama.com. Only the models come in. No town data goes out.
- **Memory:** about 5 GB of free memory while it works.
- **Time:** with a graphics card, a few hundred requests can take a few hours the first time. Without one, they can take days. Later, it reads only the new requests.
- After staff use another local AI in Townlight, this work rests for a minute. It also stops for a few seconds in each minute, so that a waiting draft can start. A draft can still take about a minute longer while this work runs, and more on a computer without a graphics card.

### Turn it on or off

Open **Settings** and find **Find repeats with a local AI**.

- Choose **Turn on the local AI**. The download starts by itself. If the models are already on the computer, nothing is downloaded.
- Choose **Turn off the local AI** to stop. The AI piles that nobody decided go away, and the rule piles come back. Piles that a person decided stay.
- Other staff see the state but no button. The screen says "Only a Townlight administrator can turn this on."
- Townlight writes each change in the audit log.

The screen shows how far the work is:

- **Off** — fixed rules only.
- **On. The work starts soon.**
- **On. Downloading the models.** — with the part that is here.
- **On. Comparing requests.** — with the step and the time left in this step. You can keep working. The old piles stay until the work is done.
- **On. All open requests are compared.** — with the time it finished.
- **On, but there is a problem.** — with the reason. Townlight tries again by itself. Until then you keep the piles you have.
- **On, but not working now.** — if this stays, ask your administrator to look at System Health.

### How good is it

We tested it with 338 made-up requests. It found 150 of 182 repeat pairs. The fixed rules found 4. In its piles, 6 of 130 requests were in the wrong pile. When fewer requests are repeats, more of its piles can be wrong: up to about 9 of 100 requests in our earlier trial. Real requests can give other numbers. So read each pile before you confirm it.

If your town promised people that they can ask for work without AI, keep the local AI off. There is no switch for one single request.

## Marks and "Records we do not keep"

Townlight can put three marks on a request:

- **Too vague** — the request names no record, thing, or period that a clerk can search.
- **We do not keep this** — the ask matches the town's own list of records it does not keep. The town writes that list, with who does keep them.
- **A person must read this** — a scan, or a file with no readable text. It stays open until a person reads the file.

Open a request to see its marks. Each mark shows "Townlight suggests" or "Confirmed", a reason, and an **Evidence:** line when there is evidence.

- Choose **Yes** to confirm a mark. The message says "Mark confirmed. It stays on this request."
- Choose **No, it is fine** to dismiss a mark. The message says "Mark dismissed. It left the list."
- **A person must read this** has one button only. Open the file, read it, and choose **I read the file**. The mark then says "The file was read". Right after your own press, a mark says "You read the file" or "You confirmed this". If someone chose **Yes** on this mark in an older version, the button is still there. Until a person chooses it, the answer "We do not keep this" cannot be used.

Dismissed marks leave the lists. They stay in the audit log.

The town writes the **Records we do not keep** list in **Settings**. For each record, fill in:

- **Record name**
- **Words in a request** — separate words with commas
- **Who keeps it**

Choose **Add a record we do not keep** to add a row. Choose **Remove** to remove a row. Choose **Save settings** to save the list.

Townlight cannot know that a record does not exist. Only a search shows that.

## Work on one request

Choose a row or a request number in the list. The request panel opens. It shows:

- **Number**, **Requester**, **Received**, **Contact**, and **Status**
- **Request text**. The help line says "Text from the requester is shown as plain words. Townlight never follows links or runs it."
- **Due date**, with the law, the count, the explanation, and **Days skipped**
- **Marks**
- **Answer**, with a letter that is ready to read. See "Answer a request".
- **Piles**
- **Where this came from**, with the source, any attachments, and the original file

Every open request shows the box **Received date**. If the date is wrong, put in the right date and choose **Use another date**. The box then shows who checked the date. You can correct it again while the request is open. An answered or closed request has no buttons for the received date and the due date.

If Townlight guessed the received date, the box also says **Received date guessed**. If the date could not be read, it says **Received date could not be read**. Look at the original request. Then choose **The date is right**, or put in the right date and choose **Use another date**.

Townlight counts the due date again after this check. If a person set or checked the due date before, it stays, and the screen says so: "A person set or checked the due date, so it did not change. Check that it still fits the received date."

If an original file is saved, the panel says "The original file is saved with this request. A person must read it." Choose **Open the original**. After you read it, choose **I read the file** on the mark.

- A picture is shown as a picture. The caption says "<name> — shown as a picture. Nothing in the file can run."
- Other files are not shown. The panel says the file "is not a picture. Save it and open it in a safe viewer." and "Nothing in the file runs in Townlight."
- Choose **Save the original file** to save it.

Choose **Work on this request** to switch to the **Work on one request** tab in Records. That tab opens the same request for Records work. What you typed there for one request goes away when you open another one, so finish one request first. The review before **Attach Release Copy** names the document and the request number. Read both. If it cannot open, the screen says "This request could not be opened. Try again."

Choose **Close**, or press Escape, to close the panel.

## Answer a request

Open a request. The words of the requester stand above the letter. If they are long, choose **Show all of the request**. Below them, the **Answer** box shows a letter. Townlight fills it from the town's standard text and from facts in the records system: the name, the number, the dates, the town's own list, and the released copies. No AI writes this letter. Words from the request never go into it.

**Townlight sends nothing.** You copy each letter and send it yourself, one by one.

There are four kinds of answer:

| Kind | When you can use it |
|---|---|
| **Released copies** | Each document on the request has a release copy. |
| **We do not keep this** | The request matches the town's list. You read the whole request, and it asks for nothing else. |
| **Question to the requester** | You confirmed that the request is too vague. |
| **Acknowledgement** | The request is new and has no acknowledgement yet. |

The box says why Townlight offers this letter. It also says why another kind cannot be used now. For example:

- Only a part of the request is about records you do not keep. Answer the other part too. This shows when a person dismissed a mark for another record of the request, or when your list has a record that no mark names.
- A file of the request has no text that Townlight can read. Open the file, read it, and choose **I read the file**.
- The received date is a guess. Check it first in the box **Received date**. A letter with a guessed date cannot be approved.
- A document has no release copy yet.

### Approve, send, and close

1. Read the letter. Change it if you need to.
2. For **We do not keep this**: read the whole request. Then tick **I read the whole request. It asks for nothing else.** The approve button and Ctrl+Enter work only after that. Townlight cannot decide this for you. If the request has words that may ask for more, the box says "Check this first. The request also has these words:" with the words. They are only a hint. The tick goes away when you open another request, or when the words of the request, the kind, the letter, or the marks change. An approval counts only for the words that were on your screen. Townlight saves who ticked it and when.
3. Choose **Approve this answer**, or press Ctrl+Enter while you are in the Answer box. The button works only after the letter is on the screen. Ctrl+Enter works only when the last line of the letter is in view. If it is not, the first press scrolls the letter and approves nothing. The same keys work for **Mark answered and close**, with the same rule. One press approves one request. A key that you hold down does nothing more. Release it before the next press.
4. If the box says "Do this before you close the request:", do each step of the list before you send the letter. For example, save a decision to release or redact. Choose **Work on one request** in the box. It opens this request on that tab. Then come back to the **Request pile** tab. The list does not stop the approval, but **Mark answered and close** is off until the list is gone.
5. Choose **Copy the letter** and **Copy the address**. Paste them into your mail program and send the letter.
6. Choose **Mark answered and close**. Townlight exports the response, builds the release package when the request needs one, marks the request answered, and closes it.

If nobody confirmed the mark "We do not keep this" yet, the box says "This also confirms the mark: We do not keep this." Your approval then confirms it, for this one request.

When the letter is approved, **Why** stands right above **Mark answered and close**. Read it before you close. The box can say:

- "The requester sent a message after the letter was approved. Read it before you close the request." You can still close the request.
- "The words of the request changed after the letter was approved. Read and approve the letter again." You cannot close the request before the new approval. This line stands at the top of the box.

If a step of the closing fails, the box says which part is done. If the box also says "Press the button again.", choose **Mark answered and close** again. Townlight goes on from there. If it does not say that, a second press does not help: do what the message says first. It does not do a finished step twice, except when a copy changed in the meantime. Then the box asks you to read and approve the letter again, and Townlight makes the export and the release package new.

"Approved letter" always means the text that you see in the box. Only that text can be copied as approved, and Townlight closes the request only with that text. If you open another kind of letter, it is not approved. **Keep the approved letter** shows the approved one again.

If another person approved a different letter after you read yours, Townlight does not close the request with your press. It shows the new letter and says that it is new. If you already sent a letter, you sent a different one. Read the new letter and choose **I read the new letter**. Only then can you copy it or close the request.

To change an approved letter, choose **Change the letter**. The approved letter counts until you approve the new one.

A question or an acknowledgement does not close the request. Choose **Save this question** or **Save this acknowledgement**. Townlight puts the letter in the local list of notices. Send it yourself.

If a person or the local AI already wrote a draft, the box shows that draft. **Use the standard answer instead** changes only the box. Nothing is saved until you approve.

If no standard answer fits, choose **Write my own answer**. It opens the request on the **Work on one request** tab.

### Letters that are not saved

If you change a letter and go to another request, Townlight keeps your text and shows "Not saved." with the number of the request. Choose **Open it** to go on, or **Throw it away**. If a new letter takes the place of your text, your text stays below it under "Your earlier text (not saved)". This text is only in the open app.

- **You go to another request, to the tab Work on one request, to another page of Staff, or to IT/Admin:** Townlight keeps the text and asks nothing. It is there when you come back.
- **You switch to Resident/Public, or you choose Sign Out:** Townlight asks first: "Leave text that is not saved? Townlight throws it away:" with the names of the letters. Choose **Cancel** to stay and keep the text. Choose **OK** to leave. The text is then gone, also from the memory of the app, and you cannot get it back. If the sign-out fails, you stay signed in and the text stays.
- **You close the app:** the text is gone.

The same is true for a text for a pile and for the standard answers in the settings.

### One text for a pile

A pile that you confirmed as the same request has the box **One answer for this pile**.

1. Write one text and choose **Use this text for this pile**. This approves nothing.
2. Choose **Start with the first**. Townlight opens one request with its own letter.
3. Approve, copy, and close it. The next request opens by itself.

Each letter needs its own approval. Nobody can approve a whole pile with one press. Choose **Skip** to leave a request for later, or **Stop** to go back to the pile. A request that has no fitting letter shows **Needs a look**, with the reason. Open it by its number.

### Standard answers

Open **Settings** and find **Standard answers**. There is one text for each kind of answer. A word in braces, such as {name} or {number}, is a field that Townlight fills in. **Fields that Townlight fills in** lists all of them. If a field is empty for a request, Townlight leaves out that whole line. So put {keepers} on a line of its own.

Choose **Save** below a text to use it for new letters. Choose **Use the built-in text again** to go back. Approved letters stay as they are.

Ask your town's lawyer which sentences your state needs. The built-in texts name no law and no way to appeal.

## Use a copy that was released before

Many people ask for the same record. When a request was answered with a copy, Townlight can offer that copy for the next request that asks for the same. **A person decides everything.** Townlight only offers. It attaches, approves, and closes nothing by itself.

Townlight cannot know who a copy is about. So the default is no: a copy is offered only after a named person said that anyone may have it.

### Say who may have a copy

After you close a request with released copies, the box **Released copies** asks for each copy: **May other people get this copy too?** Nothing is chosen for you. The request is closed already, so the question holds nothing up.

- **Anyone who asks may have this copy** — Townlight can offer it for later requests. Look at the copy first. A personnel file, a medical record, or a file about one private person is not for anyone.
- **Only this requester** — Townlight does not offer it to others.
- **Decide later** — nothing is saved, and Townlight does not offer the copy.

If the box says "This request may be about the person who asked.", **Anyone who asks may have this copy** works only after you tick **I checked: this copy is not about the requester or another private person.** Townlight finds this by a few words only. It misses cases. No warning does not mean that a copy has no private facts.

Townlight saves your name and the day. For some copies "Anyone" is off, and the box says why. If a person said no for the same file in another answer, your "Anyone" is saved, but Townlight does not offer the copy until that choice is changed too.

In a pile, Townlight stays on the request when there is such a question. Answer it, or choose **Decide later**. Then choose **Next request**.

### Attach a copy to a new request

Open the new request. If a released copy fits, the box **These copies were released before** stands above **Answer**. It shows the title, the file, the day, the person who released it, the number of the earlier request, and why Townlight offers it.

1. Choose **Save a copy to look at**, and read the copy. Townlight saves the released copy as a new file and shows where it is. It checks the file, never replaces a file, and never gives you the original.
2. Ask yourself: is it right for this requester today? The law must still allow it, it must not be about a private person, and no newer version may exist.
3. Read the lines above the button. They show the title, the file name and the note "Same copy as released before", which the requester will read, and the exact decision that Townlight saves in your name.
4. Choose **Attach this copy**. One press attaches one copy. There is no button for all copies.
5. The **Answer** box now shows the letter for released copies. Read it, approve it, copy it, send it, and close the request, as always.

For a copy with blacked-out parts, **What was decided then** shows the earlier reason. That is history, not the decision for this request. Write your own reason in **Your reason for the blacked-out parts**. The requester can read your reason on the public status page of the request. So write no private facts and no number of another request in it.

The old title can name the first person who asked, or the first request. Then Townlight shows it under **Title then**, and you write a **New title for this request**. The button works after that. If the file name has such a name, Townlight gives the new requester a neutral one, for example released-copy.pdf. Townlight does not see a nickname or a spelling mistake, so read the title yourself. Choose **Use another title** to give any copy a new title.

Townlight does not offer copies for every request. It searches the newest 1,000 answers that have a copy for anyone. When it finds nothing, there is no box. That does not mean that nobody asked before. For a request that may be about the person who asked, that is too vague, or that has a file nobody read, Townlight does not search and says why.

### Stop a copy

You find a mistake in a copy, or the law changed:

1. Choose the filter **Answered** and open the request where the copy was released first.
2. In **Released copies**, choose **Do not offer this copy any more**. You can do this also before anybody answered the question about the copy.
3. The box says how many answered requests got the copy again. Townlight cannot take those back.
4. Write the reason. Then choose **Do not offer this copy any more** again.

From then on Townlight does not offer the copy. An open request that has it cannot be answered with it, and its box says so. The way out: choose **Work on one request**, attach a newer release copy to the same document, come back, and approve the answer again. If there is no newer copy, start a new request.

If the copy is on the private page of a requester, Townlight also takes it off that page. **It does not take a file or a recording off any other page of the city website.** If the copy is also there, remove it there too.

## Requests on the town website

People can send records requests on the town website. They come into this same pile. Each person gets a number and a private link. **A person at the town answers each request.** Townlight puts nothing on a private page by itself.

This works on the city PC that runs Townlight and is connected to the town website. The PC fetches the requests. The website cannot open the PC. When the PC is off, people can still send requests. They wait on the website until the PC is on again.

### Turn it on or off

1. Open **Settings** and go to **Town website**.
2. In **What people see if they need help**, write the name of the office, a phone number and an email. Everybody can read this text.
3. Choose **Turn on**.

The box says what the website really knows. "On, but the website does not know it yet." means that Townlight did not reach the website since you saved. It tries again by itself. "Townlight does not know yet" means that it did not reach the website since this PC started, or that this PC is not connected.

**Turn off** closes new requests. People can still open the requests they already sent, ask, and get their answer.

The box also shows when the website last connected and how many requests wait there. If it says "This PC is not connected to a town website", ask your IT person. The line below it gives the reason. Everything else in Records works without the website.

### What the requester sees

A request from the website has the box **Requester's private page**. The requester sees the request number, the status, the dates, and your questions and messages **word for word**. They do not see searches, exemption notes, names of staff or draft text.

To ask something, choose **Work on this request** and write the question in **Clarification note**. The requester reads this note word for word, so write no staff notes there. When the person answers, the request shows in the line above the list. You read the answer on the same tab, in **Request Messages**.

### Put the answer on the private page

First answer the request as always: read, approve, and close it. For a website request, the messages of the requester stand above the button. If a new message came, the press on **Mark answered and close** does not close the request, and the new message shows. Read it, then press again. Then:

1. Tick each thing that this requester may have: the answer, and each released copy. Nothing is ticked for you. Look at each file first. A file that cannot go on the page has the reason and no tick box. A line can also say that the file is the original itself. That note stops nothing.
2. Choose how long the requester can get these things, the answer and the files: 7, 14, 30, 60 or 90 days.
3. Choose the button. It names exactly what goes out, for example **Put 2 files and the answer on the page**.

Townlight sends no email. Tell the requester in your usual way. The box shows for each file if it was sent to the requester's page. For the answer it cannot show that.

If something changed since you ticked it, the tick goes away. Look again, then tick again.

### Take something back

1. Choose **Take back** at the file or at the answer.
2. Write the reason. Only staff see your name and the reason. The requester sees that the town took something back.
3. Choose **Take back** again.

New downloads stop now. A copy already on the website is closed within 15 minutes, if this PC is connected. **If the requester already saved the file, Townlight cannot remove it.**

After you take back a file, the answer letter stays on the page. It can still name the file. The box says so. Read the letter, and choose **Take back the answer too** if it names the file.

If the copy is wrong for everybody, choose **Do not offer this copy any more**. Townlight then takes the same file off every private page. If the copy came from an earlier request, the box names that request. Open it to stop the copy.

### Make a new private link

Use this when the requester lost the link. **Check first that you are talking to the requester.** Anyone with the link can open the request and its files.

1. Choose **Make a new private link**. The old link stops working.
2. Choose **Copy** or **Print**, and give the link to the requester.
3. Choose **I gave it to the requester. Hide it.**

Townlight shows the link only once and saves it nowhere. It is gone when you open another request, another page, or sign out. A copied link stays on the clipboard until you copy something else. If you lost it, make another one.

### After a restore from a backup

When you restore a backup, Townlight turns the connection to the town website off. Nothing goes to the website and nothing comes from it. The restored backup does not know what people did after it was made, so this can be wrong in it:

- a private link made after the backup stops opening, because the restored backup does not know it; an old private link that was replaced after the backup stays closed;
- an answer or a file that a person took back after the backup can show on the private page again;
- a released copy that was stopped after the backup can be offered again.

Check each request that has a private page. Take back each answer or file that came back. Then open **Settings**, **Town website**, and choose **I checked this. Connect the website again**. Townlight writes in the activity log who did this. After that, make a new private link for each request whose link stopped opening. **Turn off** in **Settings**, **Town website** closes new requests only. It does not stop the connection to the town website and does not close old links.

After the city PC is restored, the website administrator runs this command on the town website server, using the day of the backup or a day before it:

```text
python manage.py requeue_records_requests --since 2026-12-20
```

The command offers the requests that the website got since that day to the city PC again and prints counts only. A request that the city PC still has stays one request. If a new private link was made after the backup, make a new link again: the restored city PC has forgotten the new one, and the old link stays closed on the website. Wait for the next records state from the city PC before you rely on what **Settings**, **Town website** shows: Townlight sends it when it starts, when something changes, and at least once every ten minutes. The portal guide, [Public records requests: what city IT must set](portal/guide.md#public-records-requests-what-city-it-must-set), has the same steps for city IT.

After a restore, Townlight keeps the previous Data and config folders beside the profile as `.townlight-restore-old-...` folders, and the result names the pending cleanup path. Townlight does not remove those folders by itself. Once you confirm the restore worked, an administrator may remove them, because they hold a copy of the data from before the restore.

## Two clerks at the same time

Two clerks can use the pile at the same time. If someone else saved a change first, the screen keeps your typing or choices and asks you to reload. It does not overwrite the other person's work.

- **Request changed:** "This request was changed by someone else. Your date is kept. Reload the request to see the new version, then try again." Choose **Reload request**. The screen says "Request reloaded. Your typing is kept."
- **Pile changed:** "This pile was changed by someone else. Your choices are kept. Reload the pile to see the new version, then try again." Choose **Reload pile**. The screen says "Pile reloaded. Your choices are kept."
- **Settings changed:** the screen keeps your values and shows the saved settings for the other fields. It says "Settings were changed by someone else. Your changes are kept. Other fields now show the saved settings. Check them, then save again." If both of you changed the same field, it names both values, marked "yours" and "saved now". Check them, then choose **Save settings** again. If the screen cannot merge, choose **Reload settings**. The screen says "Settings reloaded. Your typing is kept. Save again to apply it."
- **Law choice changed:** "Settings were changed by someone else. Your choice is kept. Check the other settings and save again." Choose **Save choice again**.
- **Mailbox login changed:** "The mailbox login was changed by someone else. Your typing is kept. Check the fields and try again."
- **Preview changed:** "This import changed by someone else. Reload and try again." or "This import was changed by someone else. Reload the preview and try again." Reload the preview, then try again.

- **Request words changed:** "The words of the request changed. Reload the request and read it again." Nothing is approved. Choose **Reload request**. Read the new words, then tick and approve again.
- **Request not read again:** "The request could not be read again. No letter can be approved before that." with the reason. The words or the letter on the screen can be old, so the tick and the approve button are off. Choose **Reload request**.
- **Answer changed:** "Someone else changed the answer of this request. Reload and read it again." or "The facts behind this letter changed. Reload and read the letter again." Nothing is approved. Choose **Reload request**. The new letter is in the box. If you changed the old one, your text is below it. Choose **Use my earlier text** to use it.
- **Standard text or pile text changed:** "Someone else changed this text. Reload and try again." Choose **Reload**. Your text is below the new one.

## What it does not do

- **It sends no letter and no email.** An import creates no message and no notification. The result says "No message was sent." Only for a request from the town website, a person can put the answer on the private page of the requester.
- **It answers nothing by itself.** It shows a letter. A person reads, approves, and sends each one.
- **It closes nothing by itself.** A request closes only when a person chooses **Mark answered and close**.
- **It deletes nothing.** **Discard preview** drops the preview only.
- **It does not change the mailbox.** It never moves, marks, answers, or deletes mail.
- **It uses no AI unless your town turns it on.** With the local AI off, the same requests and the same town records always give the same result. Townlight treats request text as plain words. It never follows links or runs text from a request.
- **It does not find all repeats.** It can miss many repeats. It can put a wrong request in a pile. Look at each pile, and use search to look for more.
- **It cannot know that a record does not exist.** Only a search shows that.
- **The law can change.** The town checks the rule. If the law changes, or your town is in another state, set the dates by hand.
- **Other states:** set the dates by hand. Choose **My state is not in this list** or **No law — set due dates by hand**.
- **It does not know your state's rules for a letter.** Check the standard texts with your town's lawyer.
- **It does not know who a released copy is about.** A person says who may have it. A person decides again for each new request.
- It does not approve a group of requests, attach a group of copies, or put anything on a private page by itself.

## If something goes wrong

The screen can show a short sentence from the Townlight Records service. Read it and follow it. If the screen shows a **Try again** button, choose it.

| What the screen says | What to do |
|---|---|
| "You do not have permission to use the request pile. Ask a Townlight administrator for Records staff access." | Ask a Townlight administrator for Records staff access. |
| "Requests could not be loaded" or "The request pile did not answer." | Choose **Try again**. |
| "The law rules could not be read. Due dates are not counted. Ask a Townlight administrator." | Existing due dates do not change. Ask a Townlight administrator to repair the Records service. Requests added in that time get a due date at the next import or settings save after the repair. |
| "The saved law rule is not in the rule list. Due dates are not counted. Choose a law rule in settings." | Open **Settings**, choose your law, then choose **Save settings**. |
| "Counts could not be loaded." or "Counts could not be updated. Showing the last known numbers." | Choose **Try again**. The numbers may be old until they load. |
| "Some settings could not be loaded. The list still works, but due dates and new imports may not be correct." | Choose **Try again**. Check due dates and new imports after the settings load. |
| "No laws are available yet. Ask a Townlight administrator to check that the Records service is running." | Ask a Townlight administrator to check the Records service. |
| "Choose one law to continue, or choose "My state is not in this list"." | Pick one law card, then choose **Save choice**. |
| "Choose your state's law before adding requests." (hint: "Choose your state's law first.") | Save a law choice first. |
| "That file or request is too large. Choose a smaller file or fewer files at once." | Choose a smaller file, or fewer files at once. |
| "<file> is over 24 MB and was left out. Townlight reads at most 24 MB for one file." | Choose a smaller file. |
| "Townlight could not confirm the result. Reload before trying again." | Reload the page or the item, then try the step again. |
| "Townlight could not complete that step. Try again." | Choose **Try again**. |
| "Choose a date first." | Pick a date for **Another date**, then choose **Use another date**. |
| "Closed days must be dates like 2026-12-25, one per line." | Enter each closed day as YYYY-MM-DD, one on each line. |
| "After-hours time must be HH:MM, such as 17:00, or empty for none." | Enter a time like 17:00, or clear the box. |
| "Choose at least one open weekday." | Tick at least one weekday. |
| "Each record we do not keep needs a record name." | Fill in **Record name**, or remove the row. |
| "The original file could not be read." | Choose **Open the original** again. If it still fails, ask a Townlight administrator to check the saved file. |
| "This computer cannot read files safely. Use the Windows app on a secure connection." | Use the Windows app on a secure connection. |
| "No mailbox login is set up yet. Open Settings to add it." | Open **Settings** and add the mailbox login. |
| "Enter the mail server host." / "Enter a port number from 1 to 65535." / "Enter the mailbox username." / "Enter the mailbox password." | Fill in the named field. |
| "Enter the password again because the mail server, port, or username changed." | Type the password again, then choose **Save mailbox login**. |
| "Enter the Application (client) ID." / "Enter the Directory (tenant) ID." / "Enter the mailbox address." | Fill in the named field, then choose **Sign in with Microsoft** or **Sign in with Google**. |
| "Do the mailbox sign-in on the city host PC." | Do the mailbox sign-in on the city host PC. A shared staff PC cannot open the sign-in page. |
| "Townlight can only open Microsoft or Google sign-in pages." | Sign in again from Townlight. If it stays, ask a Townlight administrator to check that the Records service is running. |
| "Townlight did not receive the browser sign-in address. Try again." | Choose the sign-in button again. |
| "This sign-in is not open any more. Sign in again." | Choose the sign-in button again. |
| "The sign-in was not finished. Nothing was changed." | Choose the sign-in button again. |
| "The settings were changed by someone else. Reload and try again." | Choose **Reload settings**, check the fields, then choose **Use this mailbox** again. |
| "Microsoft needs your administrator's approval. Ask them to do step 6, then sign in again." | Ask your Microsoft 365 administrator to grant admin consent, then choose **Sign in again**. |
| "Your Google administrator does not allow this app yet. Give them the step 'Trust internal apps'." | Ask your Google Workspace administrator to trust internal apps, then choose **Sign in again**. |
| "This app can do more than read mail, so Townlight did not use it. Ask your administrator to leave only Mail.Read." (or "Mail.Read.Shared" or "the permission to read mail") | Ask your administrator to keep only the reading permission, then choose **Sign in again**. |
| "Microsoft did not give Townlight the permission to read mail. Sign in again and allow it." (or "Google ...") | Choose **Sign in again** and allow the reading permission. |
| "Microsoft did not accept the app registration." (or "Google ...") | Ask your administrator to check the app registration, then choose **Sign in again**. |
| "The sign-in has ended. This happens after a password change or a long break. Choose Sign in again. No request was lost." | Choose **Sign in again**. |
| "This account cannot open <address>. Ask your administrator for access to it." | Ask your administrator for access to the mailbox, then choose **Sign in again**. |
| "You signed in as <account>, but the mailbox is <address>. Sign in with that account." (Microsoft adds ", or tick the shared mailbox box.") | Sign in with the mailbox account, or tick the shared mailbox box for a Microsoft shared mailbox. |
| "Townlight could not reach Microsoft. Try again later." (or "Google ...") | Check the internet connection and try again later. |
| "Townlight did not find the folder <name> in this mailbox. Check its name." | Check the folder name, then choose **Sign in again**. |
| "There is too much mail since that date. Choose a later date." | Choose a later **Read mail that arrived on or after** date, then choose **Sign in again**. |
| "Townlight did not understand the answer from Microsoft. Try again later." (or "Google ...") | Try again later. |
| A message that starts "Sign-in forgotten on this PC. No mail was changed." | For Google, read whether Townlight also told Google to end the permission. For Microsoft 365, ask your administrator to delete the app registration. |
| "This request could not be opened. Try again." | Choose **Work on this request** again. |
| "This request could not be loaded" or "The request did not answer." / "This pile could not be loaded" or "The pile did not answer." | Choose **Try again**. |
| "This request was changed by someone else. Your date is kept. Reload the request to see the new version, then try again." | Choose **Reload request**, then try again. |
| "This pile was changed by someone else. Your choices are kept. Reload the pile to see the new version, then try again." | Choose **Reload pile**, then try again. |
| A note says settings were changed by someone else, and names each field both people changed, with your value and the saved value. Your values stay in the form. | Check the fields, then choose **Save settings** again. |
| "Settings were changed by someone else. Your changes are kept. Other fields now show the saved settings. Check them, then save again." | Check the fields, then choose **Save settings** again. |
| "These settings were changed by someone else. Your typing is kept. Reload settings to see the new version, then save again." | Choose **Reload settings**, then save again. |
| "The mailbox login was changed by someone else. Your typing is kept. Check the fields and try again." | Check the fields, then choose **Save mailbox login** again. |
| "This import changed by someone else. Reload and try again." or "This import was changed by someone else. Reload the preview and try again." | Reload the preview, then try again. |
| "No requests were found. Check that the files have a list of requests or email messages." | Check the file. It needs a list of requests or email messages. |
| "This row has a problem." | Clear the tick on that row, or fix the file and add it again. |
| "Already in the pile." | Nothing to do. The request is already in the list. |
| "The local AI program on the city computer does not answer. Ask your Townlight administrator to look at System Health." | Ask the administrator to check **Local AI model** in System Health. |
| "The models could not be downloaded. Check the internet connection and the free disk space. Townlight tries again by itself." | Check the internet connection and that 8 GB of disk space is free. |
| "The downloaded model is not the version that we tested, so it is not used. The piles you have now stay." | Nothing is broken. Turn the local AI off, or wait for a Townlight update. |
| "The local AI fails again and again on this computer. It may need more memory. The piles you have now stay. Townlight tries again by itself." | Close other programs, or turn the local AI off. |
| "Something went wrong in the local AI step. Townlight tries again by itself." | Wait a few minutes. If it stays, ask the administrator. |
| "The piles are not finished yet, because requests changed during the work. Add the same import again to finish them." | Choose **Add the same import again** under this sentence. It adds no request twice. The next import also finishes the piles. |
| "The local AI is off. The piles are not finished yet, because requests changed during the work. ..." | Nothing is lost. The next import of requests finishes the piles. You can also turn the local AI on and off again. |
| A sentence that a decision speaks against giving out an original. It ends with the title of the document. | Do what the sentence says: attach a copy without the private parts, or correct the decision on **Work on one request**. |
| "Not every document has a release copy yet. Attach the missing copies first." | Choose **Work on this request** and attach the missing copies. |
| "Only part of this request is about records you do not keep. Answer the other part too." | Choose **Write my own answer** or **Work on this request**. |
| "Read the whole request. Then tick: It asks for nothing else." | Read the request above the letter. Tick the box only if the letter answers all of it. |
| "The letter still has the old received date, ..." | A person corrected the received date. Put the new date from the message into the letter, then approve it. |
| "The text has a field that Townlight does not know. Use only the fields in the list." | Open **Fields that Townlight fills in** and correct the word in braces. |
| "The export file was not written. ..." with the reason, for example "The disk is full." | Correct the reason first. Then choose **Mark answered and close** again. |
| "Townlight did a step, but the request does not show it. ..." | Choose **Reload request** and look at the request before you go on. |
| "The request is not closed yet. Press the button again." | Choose **Mark answered and close** again. |
| "The copies changed after the letter was approved. Read and approve the letter again." | Read the letter, then choose **Approve this answer**. |
| "Townlight could not read the copies of this request. ..." | Townlight cannot say now if this request has a copy that was stopped. Choose **Try again**. |
| "Townlight could not look for copies that were released before. ..." | You can answer the request without it. Choose **Try again** to look again. |
| "This copy is no longer offered to others. Reload the page." | A person stopped the copy or changed the choice. Choose **Reload**. |
| "This released file is missing or was changed. Townlight did not attach it." or "... did not save it." | Ask a Townlight administrator to look at the saved file. Use another copy. |
| "The copy was not saved. ..." with the reason | Correct the reason, for example a full disk. Then save the copy again. |
| "A copy in this answer is no longer offered to others. Attach another copy or start a new request." | See [Stop a copy](#stop-a-copy). |
| "This title may also name the earlier request or the person who asked. Write another title." | Write a title without the name, the address, the mail address, or the number. |
| "Someone else changed this choice. Reload and try again." | Choose **Reload**. Look at the new choice first. |
| "Townlight could not copy the letter. It is marked now. Press Ctrl+C." | Press Ctrl+C. |
| "This PC is not connected to a town website. ..." | Give the line below it to your IT person. |
| "1 message on the website could not be read. ..." | Ask your IT person to look at the key file of the website. The message can be a records request. |
| "2 messages from the website failed for more than an hour. ..." | Ask your IT person to look at the log of the PC. The messages stay on the website and come again. |
| For your IT person: "This version of Townlight Records has no website part." | Update Townlight. Until then this PC tells the website that requests are closed. |
| For your IT person: "The website part of Townlight Records did not start. ..." | Restart Townlight. If this stays, look in the log of this PC for "Records website". Until it is repaired, this PC tells the website that requests are closed. |
| "The request is not closed. The requester wrote a new message. Read it above the button." | Read the message. Change the letter if you need to, or close the request. |
| "Townlight could not read the messages of the requester. ..." | Close the request again later. Townlight closes it only after it read the messages. |
| "The request is not closed. Something changed after you opened it. Read “Why” above the button." | Read the text next to **Why**. Choose **Work on this request** to read the message of the requester. Then close the request. |
| "Something changed, so a tick is cleared. Look again, then tick again." | Look at the files and the answer again. Then tick what the requester may have. |
| "Someone else changed this request. Look at it again." | Choose **Look again**. Every tick is empty again. |
| "Townlight could not confirm the result. Reload before trying again." on the private page | Choose **Look again**. The list shows what is on the page. |
| "This PC has no address of the town website, so it cannot make a link. The old link still works." | Ask your IT person to connect the PC to the town website. |
| "... The old link may not work any more. Look again, then make another link." | Choose **Look again**, then **Make a new private link**. |
| "A person must read this." | Open the request and read the original file. Then choose **I read the file**. |
