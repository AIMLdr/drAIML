# Store listing — drAIML WebGPU helper 0.1.0

Package: `../draiml-webgpu-helper-0.1.0.zip` (`bash ../build.sh`). Same zip for both stores.
Privacy policy URL: https://huggingface.co/spaces/PYTHAI/drAIML/blob/main/webgpu/store/PRIVACY.md
Homepage: https://pythai-draiml.static.hf.space/webgpu/index.html · Licence: MIT · Source: https://huggingface.co/spaces/PYTHAI/drAIML/tree/main/webgpu

## Name
drAIML WebGPU helper

## Summary (≤132 characters, both stores)
Checks whether this browser can use your graphics card through WebGPU, and shows exactly how to switch it on.

## Description
Some browsers ship WebGPU switched off, or cannot find your graphics card. That includes Chrome, Brave and Edge on Linux,
Firefox outside Windows, and computers whose card is blocklisted. Web apps that compute on the GPU then run slowly on the
processor, or not at all. drAIML is one of them: an open healthcare consultation app that runs its Bonsai model in your browser.

Click the toolbar button and the helper:
• asks the browser for a graphics adapter and describes it (vendor, architecture, features, limits);
• runs one small compute shader over 65,536 numbers and checks every result;
• gives a verdict: works, software only, failed the test, no card, or WebGPU switched off;
• shows the steps for your browser and system, opening the right flag page in one click (Chromium browsers);
• keeps the verdict on its badge: ✓, ! or ✕.

On drAIML's own pages it tells the donation panel the helper is installed, so "Check this browser's graphics card" opens it.

Prefer to switch WebGPU on for every browser at once? The drAIML page links small installers for Linux, macOS and Windows that
set the same flags. They have an undo.

Privacy: no permissions, no data collected, nothing sent anywhere. Open source, MIT.

## Category
Chrome Web Store: Developer Tools · addons.mozilla.org: Web Development

## Chrome Web Store — privacy practices tab
- Single purpose: check whether WebGPU works in this browser and explain how to switch it on.
- Permissions: none requested.
- Host access (content script on pythai-draiml.static.hf.space, 127.0.0.1:8766, localhost:8766): lets drAIML's page detect the
  helper and ask it to open the check. It reads no page content.
- Remote code: no. All code is in the package.
- Data usage: collects none of the listed data types. Certify: not sold, not used for unrelated purposes, not used for credit.

## addons.mozilla.org notes for reviewers
No build step, no minified or generated code: the package is the source. The gecko id is `webgpu-helper@draiml.pythai.net`.
The background script only opens the check after install, sets the badge from the popup's result, and opens the check when
drAIML's page asks (via the content script).

## Images (this folder)
- screenshot-1-fix-steps-1280x800.png: the verdict and fix steps on Brave/Linux before WebGPU is switched on
- screenshot-2-ready-1280x800.png: the verdict after, with the card's details
- promo-small-440x280.png (Chrome small tile), promo-marquee-1400x560.png (Chrome marquee)
- Icon: ../extension/icons/icon128.png

## Submitting (needs the owner's accounts)
- Chrome Web Store: https://chrome.google.com/webstore/devconsole (one-time USD 5 developer registration) → New item → upload the zip → fill the tabs above.
- Firefox: https://addons.mozilla.org/developers/addon/submit/ → upload the zip → listed (public) or unlisted (self-hosted signed .xpi).
- Edge Add-ons (optional): https://partner.microsoft.com/dashboard/microsoftedge → the same zip.
