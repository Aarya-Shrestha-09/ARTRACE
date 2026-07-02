import { pgTable, text, integer, timestamp, primaryKey } from "drizzle-orm/pg-core";
import { usersTable } from "./users";
import { equipmentTable } from "./equipment";

export const favoritesTable = pgTable("favorites", {
  userId: text("user_id").notNull().references(() => usersTable.id),
  equipmentId: integer("equipment_id").notNull().references(() => equipmentTable.id),
  createdAt: timestamp("created_at").notNull().defaultNow(),
}, (table) => [
  primaryKey({ columns: [table.userId, table.equipmentId] }),
]);

export type Favorite = typeof favoritesTable.$inferSelect;
