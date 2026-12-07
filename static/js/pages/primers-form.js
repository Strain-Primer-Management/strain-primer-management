// Live sequence tools on the primer form (templates/primers/primer_form.html, SCRUM-152).
// While the person types, show the length, the GC percentage and the reverse complement.
// This is only a convenience: the server cleans, validates and calculates again when the primer
// is saved, and never trusts these numbers. No melting temperature here: Tm comes from the server.
//
// The rules below mirror the Python code. If one changes there, change it here too:
//   - cleaning and allowed letters: clean_sequence() in apps/primers/sequence.py (the rule the
//     form saves with; it does NOT remove digits, so digits are shown as "not allowed")
//   - GC percentage: gc_content() in apps/core/sequence.py
//   - reverse complement: reverse_complement() in apps/core/sequence.py
(() => {
  const ALLOWED_BASES = "ACGT";
  const COMPLEMENT = { A: "T", C: "G", G: "C", T: "A" };

  const tools = document.querySelector("[data-sequence-tools]");
  const input = tools && document.getElementById(tools.dataset.sequenceInput);
  if (!tools || !input) {
    return;
  }
  const message = tools.querySelector("[data-tools-message]");
  const lengthOutput = tools.querySelector("[data-tools-length]");
  const gcOutput = tools.querySelector("[data-tools-gc]");
  const revcompOutput = tools.querySelector("[data-tools-revcomp]");

  // Same as clean_sequence(): no whitespace, upper case, no leading 5'- and no trailing -3'.
  function cleanSequence(raw) {
    return raw
      .replace(/\s+/g, "")
      .toUpperCase()
      .replace(/^5['’′]-?/, "")
      .replace(/-?3['’′]$/, "");
  }

  // Round to one decimal like Python's round(): an exact tie goes to the even digit
  // (31.25 gives 31.2), while toFixed() alone would give 31.3.
  function roundToTenth(value) {
    const [whole, fraction] = value.toFixed(20).split(".");
    const isTie = /^50*$/.test(fraction.slice(1));
    if (!isTie) {
      return value.toFixed(1);
    }
    const tenths = Number(whole + fraction[0]);
    return ((tenths % 2 === 0 ? tenths : tenths + 1) / 10).toFixed(1);
  }

  // Same as gc_content(): share of G and C in percent, one decimal. Needs a non-empty sequence.
  function gcPercent(letters) {
    let gcCount = 0;
    for (const base of letters) {
      if (base === "G" || base === "C") {
        gcCount += 1;
      }
    }
    return roundToTenth((gcCount / letters.length) * 100);
  }

  // Same as reverse_complement(): swap A<->T and C<->G, then reverse.
  function reverseComplement(letters) {
    return Array.from(letters, (base) => COMPLEMENT[base]).reverse().join("");
  }

  // Only touch the page when the text really changes (the message is read out by screen readers).
  function setText(element, text) {
    if (element.textContent !== text) {
      element.textContent = text;
    }
  }

  function update() {
    const letters = cleanSequence(input.value);
    const badLetters = [...new Set(letters)].filter((c) => !ALLOWED_BASES.includes(c)).sort();
    const isInvalid = badLetters.length > 0;

    // The error is written as text; the red colour is only a second signal.
    setText(
      message,
      isInvalid
        ? `The sequence may only contain the letters ${[...ALLOWED_BASES].join(", ")}. Not allowed: ${badLetters.join(", ")}.`
        : "",
    );
    message.classList.toggle("sequence-tools-error", isInvalid);

    if (isInvalid || letters === "") {
      setText(lengthOutput, "–");
      setText(gcOutput, "–");
      setText(revcompOutput, "–");
      return;
    }
    setText(lengthOutput, `${letters.length} bp`);
    setText(gcOutput, `${gcPercent(letters)} %`);
    setText(revcompOutput, reverseComplement(letters));
  }

  tools.hidden = false;
  input.addEventListener("input", update);
  update();
})();
