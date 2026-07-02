import { pgTable, serial, text, boolean, numeric, integer, timestamp, json } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod/v4";
import { usersTable } from "./users";

export const equipmentTable = pgTable("equipment", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull().references(() => usersTable.id),
  title: text("title").notNull(),
  manufacturer: text("manufacturer"),
  modelNumber: text("model_number"),
  category: text("category").notNull(),
  description: text("description").notNull(),
  condition: text("condition").notNull(),
  purchaseYear: integer("purchase_year"),
  calibrationStatus: text("calibration_status"),
  accessories: text("accessories"),
  dailyRate: numeric("daily_rate", { precision: 10, scale: 2 }).notNull(),
  weeklyRate: numeric("weekly_rate", { precision: 10, scale: 2 }),
  monthlyRate: numeric("monthly_rate", { precision: 10, scale: 2 }),
  depositAmount: numeric("deposit_amount", { precision: 10, scale: 2 }).notNull(),
  shippingAvailable: boolean("shipping_available").notNull().default(false),
  pickupAvailable: boolean("pickup_available").notNull().default(true),
  latitude: numeric("latitude", { precision: 10, scale: 7 }),
  longitude: numeric("longitude", { precision: 10, scale: 7 }),
  locationVisibility: text("location_visibility").notNull().default("approximate"),
  location: text("location"),
  researchDiscipline: text("research_discipline"),
  availableFrom: text("available_from"),
  availableTo: text("available_to"),
  requiredTraining: text("required_training"),
  imageUrls: json("image_urls").$type<string[]>().notNull().default([]),
  verified: boolean("verified").notNull().default(false),
  ownershipVerified: boolean("ownership_verified").notNull().default(false),
  safetyCertified: boolean("safety_certified").notNull().default(false),
  verifiedOwner: boolean("verified_owner").notNull().default(false),
  serialNumber: text("serial_number"),
  lastMaintenanceDate: text("last_maintenance_date"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
  updatedAt: timestamp("updated_at").notNull().defaultNow(),
});

export const insertEquipmentSchema = createInsertSchema(equipmentTable).omit({ id: true, createdAt: true, updatedAt: true });
export type InsertEquipment = z.infer<typeof insertEquipmentSchema>;
export type Equipment = typeof equipmentTable.$inferSelect;
