import { pgTable, serial, text, boolean, numeric, integer, timestamp, pgEnum } from "drizzle-orm/pg-core";
import { usersTable } from "./users";
import { rentalsTable } from "./rentals";

export const transactionStatusEnum = pgEnum("transaction_status", [
  "pending",
  "authorized",
  "captured",
  "escrow",
  "released",
  "refunded",
  "partially_refunded",
  "failed",
]);

export const transactionsTable = pgTable("transactions", {
  id: serial("id").primaryKey(),
  rentalId: integer("rental_id").notNull().references(() => rentalsTable.id),
  renterId: text("renter_id").notNull().references(() => usersTable.id),
  ownerId: text("owner_id").notNull().references(() => usersTable.id),
  subtotal: numeric("subtotal", { precision: 10, scale: 2 }).notNull(),
  depositAmount: numeric("deposit_amount", { precision: 10, scale: 2 }).notNull().default("0"),
  platformFee: numeric("platform_fee", { precision: 10, scale: 2 }).notNull(),
  processingFee: numeric("processing_fee", { precision: 10, scale: 2 }).notNull(),
  shippingFee: numeric("shipping_fee", { precision: 10, scale: 2 }).notNull().default("0"),
  taxAmount: numeric("tax_amount", { precision: 10, scale: 2 }).notNull().default("0"),
  totalAmount: numeric("total_amount", { precision: 10, scale: 2 }).notNull(),
  currency: text("currency").notNull().default("usd"),
  status: transactionStatusEnum("status").notNull().default("pending"),
  stripePaymentIntentId: text("stripe_payment_intent_id"),
  stripeChargeId: text("stripe_charge_id"),
  refundAmount: numeric("refund_amount", { precision: 10, scale: 2 }),
  refundReason: text("refund_reason"),
  depositRefunded: boolean("deposit_refunded").notNull().default(false),
  notes: text("notes"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
  updatedAt: timestamp("updated_at").notNull().defaultNow(),
});

export type Transaction = typeof transactionsTable.$inferSelect;
