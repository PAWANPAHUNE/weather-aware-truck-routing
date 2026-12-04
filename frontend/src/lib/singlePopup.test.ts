import { expect, test } from "vitest";
import { singlePopup } from "./singlePopup";

const fake = () => {
  const popup = { removed: false, remove: () => void (popup.removed = true) };
  return popup;
};

test("showing a popup closes the one before it", () => {
  const slot = singlePopup();
  const first = fake();
  const second = fake();
  slot.show(first);
  slot.show(second);
  expect([first.removed, second.removed]).toEqual([true, false]);
});

test("clearing closes the open popup, so old numbers never outlive their trip", () => {
  const slot = singlePopup();
  const popup = fake();
  slot.show(popup);
  slot.clear();
  expect(popup.removed).toBe(true);
});
