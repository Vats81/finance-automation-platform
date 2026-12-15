"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { SAMPLE_LIST, checkList } from "@/lib/demos/gstin";

export function GstinDemo() {
  const [text, setText] = useState(SAMPLE_LIST);
  const { results, tooMany } = checkList(text);
  const bad = results.filter((r) => !r.valid).length;

  return (
    <div>
      <label htmlFor="gstins" className="mb-1 block text-sm font-medium">
        GSTINs, one per line (or separated by commas)
      </label>
      <textarea
        id="gstins"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={6}
        spellCheck={false}
        className="w-full rounded-md border border-slate-300 p-3 font-mono text-sm"
      />
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <Button type="button" variant="secondary" onClick={() => setText(SAMPLE_LIST)}>
          Use the samples
        </Button>
        <Button type="button" variant="secondary" onClick={() => setText("")}>
          Clear
        </Button>
        {results.length > 0 && (
          <p aria-live="polite" className="text-sm text-slate-600">
            {results.length} checked: {results.length - bad} look right, {bad} need attention.
          </p>
        )}
      </div>
      {tooMany && <p className="mt-2 text-sm text-red-600">Only the first 500 are checked.</p>}

      {results.length > 0 && (
        <div className="mt-6 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Result for each GSTIN</caption>
            <thead>
              <tr className="border-b border-slate-200 text-xs text-slate-500">
                <th scope="col" className="py-2 pr-4 font-medium">GSTIN</th>
                <th scope="col" className="py-2 pr-4 font-medium">Result</th>
                <th scope="col" className="py-2 pr-4 font-medium">State</th>
                <th scope="col" className="py-2 pr-4 font-medium">PAN</th>
                <th scope="col" className="py-2 font-medium">Holder</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.input} className="border-b border-slate-100 align-top">
                  <td className="py-2 pr-4 font-mono">{r.input}</td>
                  <td className="py-2 pr-4">
                    {r.valid ? (
                      <span className="font-medium text-green-700">✓ Looks right</span>
                    ) : (
                      <span className="text-red-700">
                        <span className="font-medium">✗ Not right</span>
                        <span className="block text-xs">{r.problems.join(" ")}</span>
                      </span>
                    )}
                  </td>
                  <td className="py-2 pr-4">{r.state ?? ""}</td>
                  <td className="py-2 pr-4 font-mono">{r.pan ?? ""}</td>
                  <td className="py-2">{r.holder ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="mt-6 text-sm text-slate-600">
        &ldquo;Looks right&rdquo; means the shape and last character are correct. It does not mean the number is
        registered or active: look it up on the GST portal before relying on it. Special numbers (for example
        for overseas service providers or tax deductors) follow other patterns and may be marked not right.
      </p>
    </div>
  );
}
