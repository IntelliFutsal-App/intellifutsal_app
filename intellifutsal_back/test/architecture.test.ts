/**
 * Architecture fitness functions: the dependency rule of the hexagon is
 * checked on every test run by following import statements transitively.
 *   - the domain layer depends on nothing but itself (no framework, ORM or
 *     HTTP client);
 *   - the profiling use case reaches only domain code, its mapper and shared
 *     constants, never infrastructure, interface, composition or I/O packages.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";

const SRC = path.resolve(__dirname, "..", "src");
const IMPORT = /(?:import|export)\s[^'"]*?from\s+['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)/g;

const resolve = (from: string, spec: string): string | null => {
    const base = path.resolve(path.dirname(from), spec);
    for (const c of [base + ".ts", path.join(base, "index.ts")]) if (fs.existsSync(c)) return c;
    return null;
};

/** All files and external packages reachable from `entry` through imports. */
const closure = (entries: string[]) => {
    const files = new Set<string>(), packages = new Set<string>(), stack = [...entries];
    while (stack.length) {
        const f = stack.pop()!;
        if (files.has(f)) continue;
        files.add(f);
        for (const m of fs.readFileSync(f, "utf8").matchAll(IMPORT)) {
            const spec = (m[1] ?? m[2])!;
            if (spec.startsWith(".")) {
                const r = resolve(f, spec);
                if (r) stack.push(r);
            } else packages.add(spec.split("/")[0]);
        }
    }
    return { files: [...files].map(f => path.relative(SRC, f)), packages: [...packages] };
};

const walk = (dir: string): string[] => fs.readdirSync(dir, { withFileTypes: true })
    .flatMap(d => d.isDirectory() ? walk(path.join(dir, d.name)) : d.name.endsWith(".ts") ? [path.join(dir, d.name)] : []);

test("domain layer is self-contained and framework-free", () => {
    const { files, packages } = closure(walk(path.join(SRC, "domain")));
    assert.deepEqual(files.filter(f => !f.startsWith("domain" + path.sep)), []);
    assert.deepEqual(packages, []);
});

test("profiling use case depends only on the domain, its mapper and shared constants", () => {
    const { files, packages } = closure([path.join(SRC, "application", "use-cases", "profiling.use-case.ts")]);
    const forbidden = files.filter(f => /^(infrastructure|interface|composition)\b/.test(f));
    assert.deepEqual(forbidden, []);
    assert.deepEqual(packages.filter(p => ["axios", "typeorm", "express", "pg"].includes(p)), []);
});

test("concrete adapters are wired only in the composition root", () => {
    const users = walk(SRC).filter(f => /new (HttpInferenceAdapter|AthleteDirectoryAdapter|ProfileStoreAdapter)\(/
        .test(fs.readFileSync(f, "utf8"))).map(f => path.relative(SRC, f));
    assert.deepEqual(users, [path.join("composition", "profiling.composition.ts")]);
});
