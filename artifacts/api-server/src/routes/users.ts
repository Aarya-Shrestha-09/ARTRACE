import { Router } from "express";
import { db, usersTable, equipmentTable } from "@workspace/db";
import { eq, desc } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { logger } from "../lib/logger";

const router = Router();

// GET /api/users/me — get or auto-create current user
router.get("/users/me", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    let user = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    if (user.length === 0) {
      const [created] = await db.insert(usersTable).values({
        id: userId,
        name: "New Researcher",
        email: `${userId}@lablink.io`,
        verified: false,
        verificationLevel: 0,
        institutionVerified: false,
        identityVerified: false,
        reputationScore: "5.00",
      }).returning();
      return res.json(formatUser(created));
    }
    return res.json(formatUser(user[0]));
  } catch (err) {
    logger.error({ err }, "GET /users/me failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// PATCH /api/users/me
router.patch("/users/me", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { name, institution, department, position, researchInterests, avatarUrl, bio } = req.body;
    const [updated] = await db.update(usersTable)
      .set({ name, institution, department, position, researchInterests, avatarUrl, bio, updatedAt: new Date() })
      .where(eq(usersTable.id, userId))
      .returning();
    if (!updated) return res.status(404).json({ error: "User not found" });
    return res.json(formatUser(updated));
  } catch (err) {
    logger.error({ err }, "PATCH /users/me failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/users/:id — public profile
router.get("/users/:id", async (req, res) => {
  try {
    const [user] = await db.select().from(usersTable).where(eq(usersTable.id, req.params.id)).limit(1);
    if (!user) return res.status(404).json({ error: "User not found" });
    return res.json(formatUser(user));
  } catch (err) {
    logger.error({ err }, "GET /users/:id failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/users/:id/equipment
router.get("/users/:id/equipment", async (req, res) => {
  try {
    const items = await db.select().from(equipmentTable)
      .where(eq(equipmentTable.ownerId, req.params.id))
      .orderBy(desc(equipmentTable.createdAt));
    return res.json(items.map(formatEquipmentBasic));
  } catch (err) {
    logger.error({ err }, "GET /users/:id/equipment failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

export function formatUser(u: any) {
  return {
    id: u.id,
    clerkId: u.id,
    name: u.name,
    email: u.email,
    institution: u.institution,
    department: u.department,
    position: u.position,
    researchInterests: u.researchInterests,
    bio: u.bio,
    avatarUrl: u.avatarUrl,
    verified: u.verified,
    verificationLevel: u.verificationLevel ?? 0,
    institutionVerified: u.institutionVerified ?? false,
    identityVerified: u.identityVerified ?? false,
    responseRate: u.responseRate ? parseFloat(u.responseRate) : 100,
    reputationScore: parseFloat(u.reputationScore ?? "5"),
    createdAt: u.createdAt?.toISOString?.() ?? u.createdAt,
  };
}

export function formatEquipmentBasic(e: any) {
  return {
    id: e.id,
    ownerId: e.ownerId,
    title: e.title,
    category: e.category,
    description: e.description,
    condition: e.condition,
    manufacturer: e.manufacturer,
    modelNumber: e.modelNumber,
    purchaseYear: e.purchaseYear,
    calibrationStatus: e.calibrationStatus,
    accessories: e.accessories,
    requiredTraining: e.requiredTraining,
    serialNumber: e.serialNumber,
    lastMaintenanceDate: e.lastMaintenanceDate,
    dailyRate: parseFloat(e.dailyRate),
    weeklyRate: e.weeklyRate ? parseFloat(e.weeklyRate) : null,
    monthlyRate: e.monthlyRate ? parseFloat(e.monthlyRate) : null,
    depositAmount: parseFloat(e.depositAmount),
    shippingAvailable: e.shippingAvailable,
    pickupAvailable: e.pickupAvailable,
    location: e.location,
    imageUrls: e.imageUrls ?? [],
    verified: e.verified,
    ownershipVerified: e.ownershipVerified ?? false,
    safetyCertified: e.safetyCertified ?? false,
    verifiedOwner: e.verifiedOwner ?? false,
    avgRating: null,
    reviewCount: 0,
    createdAt: e.createdAt?.toISOString?.() ?? e.createdAt,
  };
}

export default router;
