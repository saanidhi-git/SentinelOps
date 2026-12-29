import type { Option, Role } from "@/lib/types";

/** The API checks all of this again. Here it only decides which buttons make sense. */

export function canEdit(role: Role): boolean {
  return role === "operator" || role === "admin";
}

export function canApprove(role: Role, option: Option): boolean {
  return option.risk?.level === "high" ? role === "admin" : canEdit(role);
}
