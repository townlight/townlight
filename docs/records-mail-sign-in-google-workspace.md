# Sign in with Google Workspace

Townlight can read new messages of a Google Workspace mailbox with a read-only sign-in. It never moves, marks, answers, or deletes mail. Google will also not let it: the app permission is `gmail.readonly`.

Your Google Workspace administrator does the 6 steps below once. Then a clerk signs in from Townlight on the city host PC. It is off until a clerk sets it up; nothing connects by itself.

## The 6 steps for the Google Workspace administrator

These are the same steps the Townlight screen shows under **Show the steps**.

1. Open `console.cloud.google.com` with an account of the town.
2. Make a project "Townlight request mailbox".
3. Turn on the Gmail API.
4. Google Auth platform: app name, support email, audience Internal.
5. Clients > Create client > Desktop app.
6. Copy the client ID, and the client secret if one is shown, into Townlight.

If Google says the administrator blocks it: Admin console > Security > Access and data control > API controls > Trust internal apps.

Notes for the administrator:

- Keep the audience **Internal**. Townlight is for the town's own mailboxes, not the public.
- Do not add other Google scopes. Townlight refuses an app that asks for more than reading mail.
- A client secret, if Google shows one, is stored only in the Records settings on the city PC. It is never shown again and never written to logs.
- Townlight opens only `https://accounts.google.com/` for Google sign-in.

## What the clerk does

1. Open **Settings** and find **Mailbox login**.
2. Choose **Google**.
3. Fill in **Client ID**.
4. Fill in **Client secret (only if Google shows one)**. Leave it empty to keep the saved one when the client ID is the same.
5. Fill in **Mailbox address**.
6. Keep **Folder** as `Inbox`, or type another folder name.
7. Optional: choose the date **Read mail that arrived on or after**.
8. Choose **Sign in with Google**.
9. Sign in on the Google page in the web browser that opens. The sign-in stops after 10 minutes.
10. Come back to Townlight. The screen shows who signed in. Check the account, then choose **Use this mailbox**.
11. The screen says "Mailbox login saved. Townlight reads new messages only."

The status line then says "Signed in with Google as \<address\> since \<date\>." and shows the last read time. If something goes wrong, the status line shows the reason and **Sign in again**.

## If it does not work

| What the screen says | What to do |
|---|---|
| "Enter the Application (client) ID." / "Enter the mailbox address." | Fill in the named field. |
| "Your Google administrator does not allow this app yet. Give them the step 'Trust internal apps'." | Ask your Google Workspace administrator to trust internal apps, then choose **Sign in again**. |
| "This app can do more than read mail, so Townlight did not use it. Ask your administrator to leave only the permission to read mail." | Ask your administrator to remove other scopes, then choose **Sign in again**. |
| "Google did not give Townlight the permission to read mail. Sign in again and allow it." | Choose **Sign in again** and allow the reading permission. |
| "Google did not accept the app registration." | Ask your administrator to check the OAuth client and its client secret, then choose **Sign in again**. |
| "You signed in as \<account\>, but the mailbox is \<address\>. Sign in with that account." | Sign in with the mailbox account. |
| "This account cannot open \<address\>. Ask your administrator for access to it." | Ask your administrator for access to the mailbox, then choose **Sign in again**. |
| "The sign-in has ended. This happens after a password change or a long break. Choose Sign in again. No request was lost." | Choose **Sign in again**. |
| "Townlight did not find the folder \<name\> in this mailbox. Check its name." | Check the folder name, then choose **Sign in again**. |
| "There is too much mail since that date. Choose a later date." | Choose a later date in **Read mail that arrived on or after**, then choose **Sign in again**. |
| "Townlight could not reach Google. Try again later." | Check the internet connection and try again later. |
| "The sign-in was not finished. Nothing was changed." | Choose **Sign in again**. |
| "Do the mailbox sign-in on the city host PC." | Do the sign-in on the city host PC. A shared staff PC cannot open the sign-in page. |

## To forget the sign-in

Choose **Forget sign-in** in **Settings**. Townlight removes the saved token on this PC first, then tells Google to end the permission. The message says whether Google was told. If Google was not told, you can end the permission in the Google Account of the mailbox.

## What has been proved

The server part is checked against a local stand-in of the Google endpoints and the screens are checked with made-up data. No real Google Workspace tenant has been used yet. The steps for a synthetic tenant are in [Mail sign-in: synthetic tenant test plan](records-mail-sign-in-tenant-test-plan.md).
