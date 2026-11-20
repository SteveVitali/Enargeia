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
    const multiline = /[\r\n]/.test(event.data ?? "");
    refusedEdit = multiline && !event.cancelable;
    if (multiline) refuse(event);
  });
  field.addEventListener("input", (event) => {
    if (refusedEdit) {
      // A noncancelable native edit may already have inserted a different value.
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
