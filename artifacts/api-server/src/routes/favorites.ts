import { Router } from "express";
import { db, favoritesTable, equipmentTable, usersTable, reviewsTable } from "@workspace/db";
import { eq, and, inArray, sql } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { formatUser } from "./users";
import { logger } from "../lib/logger";

const router = Router();

// GET /api/favorites
router.get("/favorites", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const favs = await db.select().from(favoritesTable).where(eq(favoritesTable.userId, userId));
    const equipmentIds = favs.map(f => f.equipmentId);

    if (equipmentIds.length === 0) return res.json([]);

    const items = await db.select().from(equipmentTable).where(inArray(equipmentTable.id, equipmentIds));
    const ownerIds = [...new Set(items.map(i => i.ownerId))];
    const owners = ownerIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, ownerIds))
      : [];
    const ownerMap = Object.fromEntries(owners.map(o => [o.id, o]));

    return res.json(items.map(e => ({
      id: e.id,
      ownerId: e.ownerId,
      owner: ownerMap[e.ownerId] ? formatUser(ownerMap[e.ownerId]) : undefined,
      title: e.title,
      category: e.category,
      description: e.description,
      condition: e.condition,
      dailyRate: parseFloat(e.dailyRate),
      weeklyRate: e.weeklyRate ? parseFloat(e.weeklyRate) : null,
      monthlyRate: e.monthlyRate ? parseFloat(e.monthlyRate) : null,
      depositAmount: parseFloat(e.depositAmount),
      shippingAvailable: e.shippingAvailable,
      pickupAvailable: e.pickupAvailable,
      location: e.location,
      imageUrls: e.imageUrls ?? [],
      verified: e.verified,
      avgRating: null,
      reviewCount: 0,
      createdAt: e.createdAt?.toISOString?.() ?? e.createdAt,
      manufacturer: e.manufacturer,
      modelNumber: e.modelNumber,
      purchaseYear: e.purchaseYear,
      calibrationStatus: e.calibrationStatus,
      accessories: e.accessories,
      requiredTraining: e.requiredTraining,
    })));
  } catch (err) {
    logger.error({ err }, "GET /favorites failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/favorites/:equipmentId
router.post("/favorites/:equipmentId", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const equipmentId = parseInt(req.params.equipmentId);
    if (isNaN(equipmentId)) return res.status(400).json({ error: "Invalid id" });

    await db.insert(favoritesTable).values({ userId, equipmentId }).onConflictDoNothing();
    return res.status(201).json({ equipmentId, saved: true });
  } catch (err) {
    logger.error({ err }, "POST /favorites/:equipmentId failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// DELETE /api/favorites/:equipmentId
router.delete("/favorites/:equipmentId", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const equipmentId = parseInt(req.params.equipmentId);
    if (isNaN(equipmentId)) return res.status(400).json({ error: "Invalid id" });

    await db.delete(favoritesTable).where(
      and(eq(favoritesTable.userId, userId), eq(favoritesTable.equipmentId, equipmentId))
    );
    return res.status(204).send();
  } catch (err) {
    logger.error({ err }, "DELETE /favorites/:equipmentId failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
