import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const catalog = JSON.parse(readFileSync("src/locales/en.json", "utf8"));
const errors = [];
const placeholders = (value) =>
  [...value.matchAll(/\{(\w+)\}/g)]
    .map((match) => match[1])
    .sort()
    .join(",");
function visit(directory) {
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) visit(path);
    else if (/\.(ts|vue)$/.test(path)) {
      const source = readFileSync(path, "utf8");
      for (const match of source.matchAll(/\bt\(\s*(["'])(.*?)\1/gs)) {
        const key = match[2];
        if (!catalog[key]?.trim())
          errors.push(`${path}: missing English translation for ${key}`);
      }
    }
  }
}
visit("src");
for (const [key, value] of Object.entries(catalog)) {
  if (typeof value !== "string" || !value.trim())
    errors.push(`Invalid translation: ${key}`);
  else if (placeholders(key) !== placeholders(value))
    errors.push(`Placeholder mismatch: ${key}`);
}
if (errors.length) {
  console.error(errors.join("\n"));
  process.exitCode = 1;
} else
  console.log(
    `English catalog verified: ${Object.keys(catalog).length} messages, matching placeholders.`,
  );
