# Sign in with Microsoft 365

Townlight can read new messages of a Microsoft 365 mailbox with a read-only sign-in. It never moves, marks, answers, or deletes mail. Microsoft will also not let it: the app permission is `Mail.Read`, or `Mail.Read.Shared` for a shared mailbox.

Your Microsoft 365 administrator does the 7 steps below once. Then a clerk signs in from Townlight on the city host PC. It is off until a clerk sets it up; nothing connects by itself.

## The 7 steps for the Microsoft 365 administrator

These are the same steps the Townlight screen shows under **Show the steps**.

1. Open `entra.microsoft.com` and sign in as administrator.
2. Entra ID > App registrations > New registration.
3. Name: "Townlight request mailbox". Account type: single tenant only.
4. Redirect: the type for mobile and desktop apps, `http://localhost/townlight-mail`. Register.
5. API permissions > Add > Microsoft Graph > Delegated > Mail.Read. For a shared mailbox choose Mail.Read.Shared instead.
6. Grant admin consent.
7. Copy the Application (client) ID and the Directory (tenant) ID into Townlight.

Notes for the administrator:

- Do not add other permissions. Townlight refuses an app that asks for more than reading mail.
- Do not make a client secret for Townlight. Microsoft 365 sign-in uses no client secret.
- Use `http://localhost/townlight-mail` exactly. Townlight listens only on this computer during a sign-in.
- Keep the tenant ID: Townlight opens only `https://login.microsoftonline.com/` for Microsoft sign-in.

## What the clerk does

1. Open **Settings** and find **Mailbox login**.
2. Choose **Microsoft 365**.
3. Fill in **Application (client) ID**, **Directory (tenant) ID**, and **Mailbox address**.
4. Keep **Folder** as `Inbox`, or type another folder name.
5. Optional: choose the date **Read mail that arrived on or after**.
6. Tick **This is a shared mailbox that I open with my own account** only if this is a shared mailbox that you open with your own account. Then Microsoft lets this sign-in read every mailbox you can open. Townlight reads only the one above. Safer: use an account that is only for records requests.
7. Choose **Sign in with Microsoft**.
8. Sign in on the Microsoft page in the web browser that opens. The sign-in stops after 10 minutes.
9. Come back to Townlight. The screen shows who signed in. Check the account, then choose **Use this mailbox**.
10. The screen says "Mailbox login saved. Townlight reads new messages only."

The status line then says "Signed in with Microsoft as \<address\> since \<date\>." and shows the last read time. If something goes wrong, the status line shows the reason and **Sign in again**.

## If it does not work

| What the screen says | What to do |
|---|---|
| "Enter the Application (client) ID." / "Enter the Directory (tenant) ID." / "Enter the mailbox address." | Fill in the named field. |
| "Microsoft needs your administrator's approval. Ask them to do step 6, then sign in again." | Ask your administrator to grant admin consent (step 6), then choose **Sign in again**. |
| "This app can do more than read mail, so Townlight did not use it. Ask your administrator to leave only Mail.Read." (or "Mail.Read.Shared") | Ask your administrator to remove other permissions, then choose **Sign in again**. |
| "Microsoft did not give Townlight the permission to read mail. Sign in again and allow it." | Choose **Sign in again** and allow the reading permission. |
| "Microsoft did not accept the app registration." | Ask your administrator to check the app registration (steps 3 and 4), then choose **Sign in again**. |
| "You signed in as \<account\>, but the mailbox is \<address\>. Sign in with that account, or tick the shared mailbox box." | Sign in with the mailbox account, or tick the shared mailbox box for a shared mailbox. |
| "This account cannot open \<address\>. Ask your administrator for access to it." | Ask your administrator for access to the mailbox, then choose **Sign in again**. |
| "The sign-in has ended. This happens after a password change or a long break. Choose Sign in again. No request was lost." | Choose **Sign in again**. |
| "Townlight did not find the folder \<name\> in this mailbox. Check its name." | Check the folder name, then choose **Sign in again**. |
| "There is too much mail since that date. Choose a later date." | Choose a later date in **Read mail that arrived on or after**, then choose **Sign in again**. |
| "Townlight could not reach Microsoft. Try again later." | Check the internet connection and try again later. |
| "The sign-in was not finished. Nothing was changed." | Choose **Sign in again**. |
| "Do the mailbox sign-in on the city host PC." | Do the sign-in on the city host PC. A shared staff PC cannot open the sign-in page. |

## To forget the sign-in

Choose **Forget sign-in** in **Settings**. Townlight removes the saved token on this PC first. It says "Sign-in forgotten on this PC. No mail was changed." and tells you to ask your administrator to delete the app registration at Microsoft too.

## What has been proved

The server part is checked against a local stand-in of the Microsoft endpoints and the screens are checked with made-up data. No real Microsoft 365 tenant has been used yet. The steps for a synthetic tenant are in [Mail sign-in: synthetic tenant test plan](records-mail-sign-in-tenant-test-plan.md).
