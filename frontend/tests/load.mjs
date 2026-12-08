// Compiles one self-contained TypeScript file from src/lib for the tests, with the TypeScript already installed.
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import ts from "typescript";

const out = mkdtempSync(join(tmpdir(), "lib-tests-"));

export async function load(path) {
  const source = readFileSync(new URL(`../src/lib/${path}.ts`, import.meta.url), "utf8");
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  });
  const file = join(out, `${path.replaceAll("/", "-")}.mjs`);
  writeFileSync(file, outputText);
  return import(pathToFileURL(file).href);
}
