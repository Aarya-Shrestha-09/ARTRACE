import { pgTable, serial, text, numeric, integer, timestamp, pgEnum } from "drizzle-orm/pg-core";
import { usersTable } from "./users";
import { transactionsTable } from "./transactions";

export const payoutStatusEnum = pgEnum("payout_status", [
  "pending",
  "processing",
  "paid",
  "failed",
]);

export const payoutsTable = pgTable("payouts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull().references(() => usersTable.id),
  transactionId: integer("transaction_id").notNull().references(() => transactionsTable.id),
  amount: numeric("amount", { precision: 10, scale: 2 }).notNull(),
  status: payoutStatusEnum("status").notNull().default("pending"),
  payoutDate: timestamp("payout_date"),
  stripePayoutId: text("stripe_payout_id"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});

export type Payout = typeof payoutsTable.$inferSelect;
