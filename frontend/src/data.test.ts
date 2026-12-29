import { expect, test } from "vitest";
import { advance, filterFleet, id } from "./data";
test("replay stops at the longest available history", () => {
  expect(advance(49, 50)).toBe(50);
  expect(advance(50, 50)).toBe(50);
});
test("filter respects both status and engine id", () => {
  const r = {
    engine: 3,
    cycle: 30,
    status: "normal" as const,
    prediction: 110,
    version: 4,
  };
  expect(id(3)).toBe("ENG-003");
  expect(filterFleet([r], " eng-003 ", "normal")).toEqual([r]);
  expect(filterFleet([r], "3", "critical")).toHaveLength(0);
});
