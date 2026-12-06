import { describe, expect, it } from "vitest";
import { getAuth } from "./App";
import { formatINR } from "./currency";

describe("authentication storage", () => {
  it("returns null without saved authentication", () => {
    localStorage.clear();
    expect(getAuth()).toBeNull();
  });

  describe("Indian currency formatting", () => {
    it("formats amounts in INR with Indian digit grouping", () => {
      expect(formatINR(1234567)).toBe("₹12,34,567.00");
    });

    it("uses a safe zero for invalid amounts", () => {
      expect(formatINR("not-an-amount")).toBe("₹0");
    });
  });

  it("clears malformed saved authentication instead of crashing route rendering", () => {
    localStorage.setItem("collectiq_auth", "{");
    expect(getAuth()).toBeNull();
    expect(localStorage.getItem("collectiq_auth")).toBeNull();
  });
});
