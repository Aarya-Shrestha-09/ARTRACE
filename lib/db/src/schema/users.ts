import { pgTable, text, boolean, numeric, timestamp, serial, integer } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod/v4";

export const usersTable = pgTable("users", {
  id: text("id").primaryKey(), // clerk user id
  name: text("name").notNull(),
  email: text("email").notNull().unique(),
  institution: text("institution"),
  department: text("department"),
  position: text("position"),
  researchInterests: text("research_interests"),
  bio: text("bio"),
  avatarUrl: text("avatar_url"),
  verified: boolean("verified").notNull().default(false),
  verificationLevel: integer("verification_level").notNull().default(0),
  institutionVerified: boolean("institution_verified").notNull().default(false),
  identityVerified: boolean("identity_verified").notNull().default(false),
  responseRate: numeric("response_rate", { precision: 5, scale: 2 }).default("100"),
  reputationScore: numeric("reputation_score", { precision: 4, scale: 2 }).notNull().default("5.00"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
  updatedAt: timestamp("updated_at").notNull().defaultNow(),
});

export const insertUserSchema = createInsertSchema(usersTable).omit({ createdAt: true, updatedAt: true });
export type InsertUser = z.infer<typeof insertUserSchema>;
export type User = typeof usersTable.$inferSelect;
