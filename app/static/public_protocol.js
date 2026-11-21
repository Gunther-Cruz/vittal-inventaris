const protocolField = document.getElementById("ticket-protocol");
const copyButton = document.getElementById("copy-protocol");
const copyResult = document.getElementById("protocol-copy-result");

if (protocolField && copyButton && copyResult) {
  copyButton.hidden = false;
  copyButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(protocolField.value);
      copyResult.textContent = "Protocolo copiado.";
    } catch {
      protocolField.focus();
      protocolField.select();
      copyResult.textContent = "Número selecionado para cópia manual.";
    }
  });
}
