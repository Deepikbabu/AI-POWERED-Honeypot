// Real file downloads for the Reports page.
// CSV: a plain table that opens in Excel.
// Word: the report saved as a .doc file that Word opens and can save as .docx.
// PDF: opens the browser's print window with only the report shown; choose "Save as PDF".

function save(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function downloadCsv(rows, name) {
  const esc = (x) => `"${String(x ?? '').replace(/"/g, '""')}"`;
  const lines = [['section', 'field', 'value', 'sha256'].join(',')].concat(
    rows.map((r) => [r.s, r.k, r.v, r.h].map(esc).join(',')),
  );
  // The BOM makes Excel read Tamil text and the ₹ sign correctly.
  save(new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }), name);
}

const WORD_CSS = `body{font-family:'Noto Sans',Arial,sans-serif;font-size:11pt;color:#1B2733}
.rt{width:100%;border-collapse:collapse}.rt th,.rt td{border:1px solid #D5DCE5;padding:5px 8px;text-align:left;vertical-align:top}
.rt th{background:#F3F5F8}.sh{font-size:13pt;color:#163E7A;border-bottom:2px solid #163E7A;margin:18px 0 6px}`;

export function downloadWord(selector, name) {
  const el = document.querySelector(selector);
  if (!el) return;
  const html = `<html><head><meta charset="utf-8"><style>${WORD_CSS}</style></head><body>${el.innerHTML}</body></html>`;
  save(new Blob(['\ufeff' + html], { type: 'application/msword' }), name);
}

export function printPdf() {
  window.print();
}
