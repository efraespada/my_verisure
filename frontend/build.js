import { build } from "esbuild";
import {
  readFile,
  mkdir,
  writeFile,
  cp,
  readdir,
  realpath,
} from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
const base = new URL("./", import.meta.url);
const out = new URL("../custom_components/my_verisure/frontend/", base);
const result = await build({
  entryPoints: [fileURLToPath(new URL("panel.js", base))],
  bundle: true,
  format: "esm",
  platform: "browser",
  target: "es2022",
  minify: true,
  write: false,
  legalComments: "inline",
});
const bundle = result.outputFiles[0].contents;
const version =
  JSON.stringify(
    {
      sha256: createHash("sha256").update(bundle).digest("hex"),
      ha_ui: "0.1.0-next.5",
    },
    null,
    2,
  ) + "\n";
const licenses = [];
async function collect(source, destination) {
  for (const item of await readdir(source, { withFileTypes: true })) {
    if (item.isDirectory())
      await collect(
        new URL(item.name + "/", source),
        destination + item.name + "/",
      );
    else licenses.push([new URL(item.name, source), destination + item.name]);
  }
}
const vendor = new URL("node_modules/@vypdev/ha-ui/", base);
for (const name of ["LICENSE", "NOTICE"])
  licenses.push([new URL(name, vendor), "ha-ui/" + name]);
await collect(new URL("LICENSES/", vendor), "ha-ui/LICENSES/");
licenses.push([new URL("node_modules/lit/LICENSE", base), "lit-LICENSE"]);
const require = createRequire(
  await realpath(new URL("node_modules/lit/package.json", base)),
);
async function packageLicense(name) {
  let directory = dirname(require.resolve(name));
  for (;;) {
    try {
      if (
        JSON.parse(await readFile(join(directory, "package.json"), "utf8"))
          .name === name
      )
        return join(directory, "LICENSE");
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
    const parent = dirname(directory);
    if (parent === directory) throw Error("Missing package license: " + name);
    directory = parent;
  }
}
for (const name of ["lit-element", "lit-html", "@lit/reactive-element"])
  licenses.push([
    await packageLicense(name),
    name.replace("/", "-") + "-LICENSE",
  ]);
if (process.argv.includes("--check")) {
  if (
    !(await readFile(new URL("panel.js", out))).equals(bundle) ||
    (await readFile(new URL("version.json", out), "utf8")) !== version
  )
    throw Error("Bundled panel differs from source; run pnpm build");
  for (const [source, destination] of licenses)
    if (
      !(await readFile(source)).equals(
        await readFile(new URL("licenses/" + destination, out)),
      )
    )
      throw Error("Third-party notice differs: " + destination);
  console.log("Frontend bundle and licenses match locked sources");
} else {
  await mkdir(out, { recursive: true });
  await writeFile(new URL("panel.js", out), bundle);
  await writeFile(new URL("version.json", out), version);
  for (const [source, destination] of licenses) {
    const target = new URL("licenses/" + destination, out);
    await mkdir(dirname(fileURLToPath(target)), { recursive: true });
    await cp(source, target);
  }
  console.log("Built bundled panel and third-party notices");
}
