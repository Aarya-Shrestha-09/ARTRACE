import { Router } from "express";
import { db, usersTable, equipmentTable, rentalsTable, reviewsTable, favoritesTable } from "@workspace/db";
import { eq, and, inArray, sql, count } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { logger } from "../lib/logger";

const CATEGORIES = [
  { id: 1, name: "Microscopes", slug: "microscopes", icon: "microscope" },
  { id: 2, name: "Spectrometers", slug: "spectrometers", icon: "activity" },
  { id: 3, name: "PCR Machines", slug: "pcr-machines", icon: "zap" },
  { id: 4, name: "Centrifuges", slug: "centrifuges", icon: "refresh-cw" },
  { id: 5, name: "3D Printers", slug: "3d-printers", icon: "layers" },
  { id: 6, name: "Laser Equipment", slug: "laser-equipment", icon: "target" },
  { id: 7, name: "Oscilloscopes", slug: "oscilloscopes", icon: "trending-up" },
  { id: 8, name: "Robotics", slug: "robotics", icon: "cpu" },
  { id: 9, name: "Computing Hardware", slug: "computing-hardware", icon: "server" },
  { id: 10, name: "Environmental Sensors", slug: "environmental-sensors", icon: "thermometer" },
  { id: 11, name: "Imaging Systems", slug: "imaging-systems", icon: "camera" },
  { id: 12, name: "Medical Devices", slug: "medical-devices", icon: "heart" },
  { id: 13, name: "Custom Laboratory Equipment", slug: "custom-laboratory-equipment", icon: "flask" },
];

const router = Router();

// GET /api/analytics/owner-summary
router.get("/analytics/owner-summary", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;

    const equipment = await db.select({ id: equipmentTable.id })
      .from(equipmentTable).where(eq(equipmentTable.ownerId, userId));
    const equipmentIds = equipment.map(e => e.id);
    const totalListings = equipmentIds.length;

    if (equipmentIds.length === 0) {
      return res.json({ totalEarnings: 0, activeRentals: 0, pendingRequests: 0, totalListings: 0, avgRating: null, completedRentals: 0 });
    }

    const rentals = await db.select().from(rentalsTable)
      .where(inArray(rentalsTable.equipmentId, equipmentIds));

    const totalEarnings = rentals
      .filter(r => ["completed", "active"].includes(r.status))
      .reduce((sum, r) => sum + parseFloat(r.totalPrice), 0);
    const activeRentals = rentals.filter(r => r.status === "active").length;
    const pendingRequests = rentals.filter(r => r.status === "pending").length;
    const completedRentals = rentals.filter(r => r.status === "completed").length;

    const [ratingRow] = await db.select({
      avg: sql<number>`avg(${reviewsTable.overallRating})`,
    }).from(reviewsTable).where(inArray(reviewsTable.equipmentId, equipmentIds));
    const avgRating = ratingRow?.avg ? parseFloat(String(ratingRow.avg)) : null;

    return res.json({ totalEarnings, activeRentals, pendingRequests, totalListings, avgRating, completedRentals });
  } catch (err) {
    logger.error({ err }, "GET /analytics/owner-summary failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/analytics/renter-summary
router.get("/analytics/renter-summary", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;

    const rentals = await db.select().from(rentalsTable).where(eq(rentalsTable.renterId, userId));
    const today = new Date().toISOString().split("T")[0];

    const upcomingRentals = rentals.filter(r => r.status === "approved" && r.startDate > today).length;
    const activeRentals = rentals.filter(r => r.status === "active").length;
    const pastRentals = rentals.filter(r => r.status === "completed").length;
    const totalSpent = rentals
      .filter(r => ["completed", "active"].includes(r.status))
      .reduce((sum, r) => sum + parseFloat(r.totalPrice), 0);

    const [favCount] = await db.select({ count: sql<number>`count(*)` })
      .from(favoritesTable).where(eq(favoritesTable.userId, userId));
    const savedEquipment = Number(favCount?.count ?? 0);

    return res.json({ upcomingRentals, activeRentals, pastRentals, savedEquipment, totalSpent });
  } catch (err) {
    logger.error({ err }, "GET /analytics/renter-summary failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/analytics/platform-stats
router.get("/analytics/platform-stats", async (req, res) => {
  try {
    const [listingCount] = await db.select({ count: sql<number>`count(*)` }).from(equipmentTable);
    const [userCount] = await db.select({ count: sql<number>`count(*)` }).from(usersTable);
    const [rentalCount] = await db.select({ count: sql<number>`count(*)` }).from(rentalsTable);

    const categoryCounts = await db.select({
      category: equipmentTable.category,
      count: sql<number>`count(*)`,
    }).from(equipmentTable).groupBy(equipmentTable.category);

    const countMap = Object.fromEntries(categoryCounts.map(c => [c.category, Number(c.count)]));

    return res.json({
      totalListings: Number(listingCount?.count ?? 0),
      totalUsers: Number(userCount?.count ?? 0),
      totalRentals: Number(rentalCount?.count ?? 0),
      categoryCounts: CATEGORIES.map(cat => ({ ...cat, count: countMap[cat.name] ?? 0 })),
    });
  } catch (err) {
    logger.error({ err }, "GET /analytics/platform-stats failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
