# Your health data

**Your health data belongs to you.** Handle your personal health data responsibly. drAIML does not want to know your name.

drAIML is MIT software that runs on your device. You agree only to what its agreement says: it is information, not a diagnosis. What you do with your own information is your choice, and drAIML claims no right to it.

## The practice
Health workers keep a room clean by bringing in only what is needed and leaving nothing behind. drAIML treats your words the same way.

1. **Bring in only what is needed.** No account, no name, no date of birth. Leave them out of your question too.
2. **Work in a clean place.** Your conversation is held in this tab's memory. drAIML has no server for consultations and no analytics.
3. **Take your notes with you.** **Save clientside.context** writes the conversation to a file on your device.
4. **Leave nothing behind.** **Finish and remove** clears the conversation, your keys (remembered ones too) and your library from the browser, and starts drAIML again.
5. **Come back when you want.** **Reopen a conversation you saved** reads the file in your browser. It is sent nowhere.

## `clientside.context`
The file holds your questions, drAIML's answers and their sources. It never holds an API key, a sign-in, a wallet address or which account you used.

- **With a passphrase** it is encrypted by your browser (AES-256-GCM, with a key made from your passphrase by PBKDF2-SHA256, 600,000 rounds). Nobody can open it without the passphrase, and nobody can reset it.
- **Without one** anyone who opens the file can read it. On a shared computer, use a passphrase or a memory stick.
- **Your copies are yours to look after.** A folder that syncs to a cloud service will send the file there.
- **A reopened file is marked as reopened.** It can have been edited, and its sources may have changed, so ask again before you rely on it.

## What stays, and what leaves

| What | Where it is | Removed by Finish and remove |
|---|---|---|
| Conversation, keys | this tab's memory | yes |
| Keys and settings, if you turn on **Remember on this device** | this browser, encrypted. Anyone who can use this browser can use them | no, until you press **Forget all keys**, **Clear this tab** or **Finish and remove** |
| Your library: articles on subjects you asked about, if you turned it on | this browser | yes |
| Files you saved | your device | no: delete them yourself |
| Bonsai, the model | this browser | no: **Admin**, then **Remove from this browser** |
| Agreement, settings for Bonsai, light or dark | this browser | no. They say nothing about your health |
| Sign-in to Hugging Face, or as a compute donor | this browser | no: **Sign out** |

| When you | This goes |
|---|---|
| use Bonsai, or a model on your own computer | nowhere |
| use a hosted model | your question and the passages go to that company, under its rules. drAIML cannot call them back |
| use donated compute | your question goes to a volunteer's computer. Not private |
| search for more sources | the words shown, to Europe PMC, openFDA and Hugging Face (open datasets) |
| let your library grow | at most five words, names of topics or medicines only |
| open drAIML at all | your internet address, as on any site, to Hugging Face and the public CDN that serves Streamlit's parts |

## What drAIML cannot protect you from
- Someone who can use your unlocked device, or a program on it that reads the screen or memory. A browser extension can read any page.
- Your browser's own traces: it may list the page in its history and the file in its downloads, and may write memory to disk. A private window leaves fewer.
- `Copy` puts the text on your clipboard, which other programs can read.

## If you run drAIML for other people
Running it on your own site or Space makes you responsible for it. Keep the agreement, the emergency number at the top and the sentence that no clinician has reviewed it. Do not add logging of questions. Check the law where you are: health data usually has its own rules.

How this is tested: [Sanitised testing](../tests/README.md#sanitised-testing).
