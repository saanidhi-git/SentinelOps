import { expect, test } from "vitest";
import { errorFrom } from "@/lib/api";

test("the API's own message is shown, with the fields that were wrong", async () => {
  const fields = [{ field: "body.title", message: "too short" }];
  const answer = Response.json({ error: { message: "Invalid", fields } }, { status: 422 });
  const error = await errorFrom(answer);
  expect([error.status, error.message]).toEqual([422, "Invalid. title: too short"]);
});

test("other answers still give a message", async () => {
  const error = await errorFrom(new Response("<html>", { status: 502 }));
  expect(error.message).toBe("The request failed with status 502");
});
