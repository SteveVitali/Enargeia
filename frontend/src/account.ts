function hasLineBreak(event: InputEvent) {
  return (
    /[\r\n]/.test(event.data ?? "") ||
    /[\r\n]/.test(event.dataTransfer?.getData("text/plain") ?? "")
  );
}

// The native password value may already have lost a line break by the input event.
function enhancePasswordEntry(field: HTMLInputElement) {
  const notice = document.getElementById("password-entry-status");
  const message = "This password contains a line break. The entry was refused.";
  let refusedEdit = false;

  function refuse(event: Event) {
    event.preventDefault();
    field.setCustomValidity(message);
    if (notice) notice.textContent = message;
  }

  field.addEventListener("paste", (event) => {
    if (/[\r\n]/.test(event.clipboardData?.getData("text/plain") ?? ""))
      refuse(event);
  });
  field.addEventListener("drop", (event) => {
    if (/[\r\n]/.test(event.dataTransfer?.getData("text/plain") ?? ""))
      refuse(event);
  });
  field.addEventListener("beforeinput", (event) => {
    const multiline = hasLineBreak(event);
    refusedEdit = multiline && !event.cancelable;
    if (multiline) refuse(event);
  });
  field.addEventListener("input", (event) => {
    if (refusedEdit || (event instanceof InputEvent && hasLineBreak(event))) {
      // Some replacements expose the original text only after the field has changed.
      field.value = "";
      refuse(event);
    } else {
      field.setCustomValidity("");
      if (notice) notice.textContent = "";
    }
    refusedEdit = false;
  });

  const reveal = document.querySelector<HTMLButtonElement>(
    "[data-reveal-password]",
  );
  if (reveal) {
    reveal.hidden = false;
    reveal.addEventListener("click", () => {
      const show = field.type === "password";
      field.type = show ? "text" : "password";
      reveal.textContent = show ? "Hide password" : "Show password";
    });
  }
}

const password = document.querySelector<HTMLInputElement>(
  "[data-password-entry]",
);
if (password) enhancePasswordEntry(password);
