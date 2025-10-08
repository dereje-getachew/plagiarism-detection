// Extract text Function node for n8n
// Usage: paste this code into a Function node that is connected after the Webhook node.
// It expects the webhook payload to include either `filepath` or `file_path` and will return
// { assignment_id, filename, extracted_text } in the item.json.

const fs = require('fs');

const filePath = $json.filepath || $json.file_path || $json.filePath;
if (!filePath) {
  throw new Error("Missing filepath in payload (expected 'filepath' or 'file_path')");
}

const ext = filePath.split('.').pop().toLowerCase();
let text = '';

if (ext === 'pdf') {
  const pdf = require('pdf-parse');
  const dataBuffer = fs.readFileSync(filePath);
  const data = await pdf(dataBuffer);
  text = data.text;
} else if (ext === 'docx' || ext === 'doc') {
  const mammoth = require('mammoth');
  const data = await mammoth.extractRawText({ path: filePath });
  text = data.value;
} else {
  throw new Error('Unsupported file type: ' + ext);
}

return [{
  json: {
    assignment_id: $json.assignment_id,
    filename: $json.filename,
    extracted_text: text,
  }
}];