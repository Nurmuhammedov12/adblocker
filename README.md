# PyBlock – your own ad blocker for Chrome (and Safari)

## Architecture

    blocklist.txt / EasyList ──► tools/build.py ──► extension/rules/rules.json ──► browser blocks

Python handles the filter logic (reading, checking, merging, converting). The
blocking itself happens in the browser through `declarativeNetRequest`
(Manifest V3). JavaScript is used for the browser-side parts: the on/off switch,
the counter and the YouTube scripts.


## Is that ethically correct?

You need Python 3.8 or newer, with no extra packages.

## Load it in Chrome

1. Unzip the file. Don't move the folder afterwards.
2. Open `chrome://extensions`.
3. Turn on **Developer mode** (top right).
4. Click **Load unpacked** and choose the `extension` folder.
5. Pin PyBlock to the toolbar using the puzzle icon.

## Safari (macOS)

1. Safari → Settings → Advanced → check **Show features for web developers**.
2. In the **Developer** tab, check **Allow unsigned extensions**.
3. There, click **Add Temporary Extension…** and choose the `extension` folder.
4. Turn PyBlock on under **Extensions**.
5. Allow PyBlock to access `youtube.com`, otherwise the YouTube part won't run.

Safari removes temporary extensions when you quit it, or after 24 hours.(I didn't test)
To install it permanently, you have to package it as an app with Xcode:

    xcrun safari-web-extension-packager extension/

(In older Xcode versions the tool is called `safari-web-extension-converter`.)

The counter in Safari may be inaccurate or show `–`. (It is OK)

Noş bolsun! :) 