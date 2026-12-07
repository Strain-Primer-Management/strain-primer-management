// Global JavaScript loaded on every page (deferred). Keep it tiny: plain JavaScript only,
// no frameworks, no build step. Page-specific scripts go in static/js/pages/<page>.js
// and are loaded from that page's {% block extra_js %}.

// Sequence display (templates/components/sequence.html, SCRUM-149).
// The server sends the plain letters, so the page works without JavaScript. This code makes
// them easier to read: blocks of 10 letters, and on long sequences a position number at the
// start of every line of 60 letters. It also shows the Copy button, which always copies the
// plain letters (no spaces, no numbers).
(() => {
  const BLOCK_SIZE = 10;
  const LINE_SIZE = 60;

  // Replace the content of `box` with the letters in blocks (built with textContent only).
  function renderBlocks(box, letters) {
    const fragment = document.createDocumentFragment();
    for (let start = 0; start < letters.length; start += LINE_SIZE) {
      const line = document.createElement("div");
      line.className = "sequence-line";
      if (letters.length > LINE_SIZE) {
        const number = document.createElement("span");
        number.className = "sequence-line-number";
        number.setAttribute("aria-hidden", "true");
        number.textContent = String(start + 1);
        line.append(number);
      }
      const lineLetters = letters.slice(start, start + LINE_SIZE);
      for (let i = 0; i < lineLetters.length; i += BLOCK_SIZE) {
        const block = document.createElement("span");
        block.className = "sequence-block";
        block.textContent = lineLetters.slice(i, i + BLOCK_SIZE);
        line.append(block);
      }
      fragment.append(line);
    }
    box.replaceChildren(fragment);
  }

  // Copy `text` and say whether it worked. The Clipboard API only exists on https or localhost
  // and the lab server may use plain http, so the old way (a hidden textarea) is the fallback.
  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (error) {
        // Fall through to the old way.
      }
    }
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.className = "visually-hidden";
    document.body.append(helper);
    helper.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch (error) {
      copied = false;
    }
    helper.remove();
    return copied;
  }

  // Last resort when copying failed: select the sequence so the person can press Ctrl+C.
  function selectContents(box) {
    const range = document.createRange();
    range.selectNodeContents(box);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }

  function setUpSequenceDisplay(display) {
    const box = display.querySelector("[data-sequence-text]");
    const button = display.querySelector("[data-sequence-copy]");
    const status = display.querySelector("[data-sequence-status]");
    const letters = box.textContent.replace(/\s+/g, "");
    if (!letters) {
      return;
    }
    renderBlocks(box, letters);
    button.hidden = false;
    button.addEventListener("click", async () => {
      const copied = await copyText(letters);
      if (!copied) {
        selectContents(box);
      }
      status.textContent = copied ? "Copied." : "Could not copy. Press Ctrl+C to copy the selected sequence.";
      button.focus();
    });
  }

  document.querySelectorAll("[data-sequence-display]").forEach(setUpSequenceDisplay);
})();
