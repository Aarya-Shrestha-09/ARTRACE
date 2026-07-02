import { pgTable, serial, text, integer, timestamp } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod/v4";
import { usersTable } from "./users";
import { equipmentTable } from "./equipment";
import { rentalsTable } from "./rentals";

export const reviewsTable = pgTable("reviews", {
  id: serial("id").primaryKey(),
  equipmentId: integer("equipment_id").notNull().references(() => equipmentTable.id),
  rentalId: integer("rental_id").notNull().references(() => rentalsTable.id),
  reviewerId: text("reviewer_id").notNull().references(() => usersTable.id),
  accuracyRating: integer("accuracy_rating").notNull(),
  conditionRating: integer("condition_rating").notNull(),
  communicationRating: integer("communication_rating").notNull(),
  overallRating: integer("overall_rating").notNull(),
  comment: text("comment"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});

export const insertReviewSchema = createInsertSchema(reviewsTable).omit({ id: true, createdAt: true });
export type InsertReview = z.infer<typeof insertReviewSchema>;
export type Review = typeof reviewsTable.$inferSelect;
