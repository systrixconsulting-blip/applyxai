import { describe, expect, it } from "vitest";
import { parseJd } from "./JobDescription";

describe("parseJd", () => {
  it("restores headings and bullets from flattened text", () => {
    const flat = "About the Role As a ServiceNow Developer, you will build solutions. What You'll Do - Gather requirements. - Build modules. - Fix issues. Requirements - 3 years of ServiceNow";
    const blocks = parseJd(flat);
    const kinds = blocks.map((b) => b.kind);
    expect(kinds).toEqual(["heading", "paragraph", "heading", "list", "heading", "list"]);
    expect(blocks[3]).toEqual({ kind: "list", items: ["Gather requirements.", "Build modules.", "Fix issues."] });
  });

  it("keeps structured text as paragraphs, headings and lists", () => {
    const text = "About the Role\nYou will build things.\n\nWhat You'll Do\n- Design apps\n- Test apps\n  and ship them";
    const blocks = parseJd(text);
    expect(blocks[0]).toEqual({ kind: "heading", text: "About the Role" });
    expect(blocks[1]).toEqual({ kind: "paragraph", text: "You will build things." });
    expect(blocks[3]).toEqual({ kind: "list", items: ["Design apps", "Test apps and ship them"] });
  });

  it("does not treat a long sentence as a heading", () => {
    expect(parseJd("This is a long sentence that ends with a period.")).toEqual([
      { kind: "paragraph", text: "This is a long sentence that ends with a period." },
    ]);
  });
});
