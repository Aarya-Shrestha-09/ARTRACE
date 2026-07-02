import { Router } from "express";
import { db, rentalsTable, equipmentTable, usersTable, notificationsTable } from "@workspace/db";
import { eq, and, inArray, or } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { formatUser } from "./users";
import { logger } from "../lib/logger";

const router = Router();

function formatRental(r: any, equipment?: any, renter?: any) {
  return {
    id: r.id,
    equipmentId: r.equipmentId,
    equipment: equipment ? formatEquipmentBasic(equipment) : undefined,
    renterId: r.renterId,
    renter: renter ? formatUser(renter) : undefined,
    startDate: r.startDate,
    endDate: r.endDate,
    totalDays: r.totalDays,
    totalPrice: parseFloat(r.totalPrice),
    depositPaid: r.depositPaid,
    status: r.status,
    notes: r.notes,
    createdAt: r.createdAt?.toISOString?.() ?? r.createdAt,
  };
}

function formatEquipmentBasic(e: any) {
  return {
    id: e.id,
    ownerId: e.ownerId,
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
    ownershipVerified: e.ownershipVerified ?? false,
    avgRating: null,
    reviewCount: 0,
    createdAt: e.createdAt?.toISOString?.() ?? e.createdAt,
    manufacturer: e.manufacturer,
    modelNumber: e.modelNumber,
    purchaseYear: e.purchaseYear,
    calibrationStatus: e.calibrationStatus,
    accessories: e.accessories,
    requiredTraining: e.requiredTraining,
  };
}

async function sendNotification(userId: string, type: string, title: string, body: string, link?: string) {
  await db.insert(notificationsTable).values({ userId, type, title, body, link: link ?? null }).catch(() => {});
}

// GET /api/rentals
router.get("/rentals", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { role, status } = req.query;

    const ownedEquipment = await db.select({ id: equipmentTable.id })
      .from(equipmentTable).where(eq(equipmentTable.ownerId, userId));
    const ownedIds = ownedEquipment.map(e => e.id);

    let conditions: any[] = [];
    if (role === "owner") {
      if (ownedIds.length === 0) return res.json([]);
      conditions.push(inArray(rentalsTable.equipmentId, ownedIds));
    } else if (role === "renter") {
      conditions.push(eq(rentalsTable.renterId, userId));
    } else {
      const orConditions: any[] = [eq(rentalsTable.renterId, userId)];
      if (ownedIds.length > 0) orConditions.push(inArray(rentalsTable.equipmentId, ownedIds));
      conditions.push(or(...orConditions));
    }
    if (status) conditions.push(eq(rentalsTable.status, status as any));

    const rentals = await db.select().from(rentalsTable)
      .where(conditions.length ? and(...conditions) : undefined);

    const equipmentIds = [...new Set(rentals.map(r => r.equipmentId))];
    const renterIds = [...new Set(rentals.map(r => r.renterId))];

    const equipmentItems = equipmentIds.length
      ? await db.select().from(equipmentTable).where(inArray(equipmentTable.id, equipmentIds))
      : [];
    const renters = renterIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, renterIds))
      : [];

    const eqMap = Object.fromEntries(equipmentItems.map(e => [e.id, e]));
    const renterMap = Object.fromEntries(renters.map(u => [u.id, u]));

    return res.json(rentals.map(r => formatRental(r, eqMap[r.equipmentId], renterMap[r.renterId])));
  } catch (err) {
    logger.error({ err }, "GET /rentals failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/rentals
router.post("/rentals", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { equipmentId, startDate, endDate, notes } = req.body;

    const [equip] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, equipmentId)).limit(1);
    if (!equip) return res.status(404).json({ error: "Equipment not found" });

    const start = new Date(startDate);
    const end = new Date(endDate);
    const totalDays = Math.max(1, Math.ceil((end.getTime() - start.getTime()) / (1000 * 60 * 60 * 24)));
    const totalPrice = parseFloat(equip.dailyRate) * totalDays + parseFloat(equip.depositAmount);

    const [rental] = await db.insert(rentalsTable).values({
      equipmentId,
      renterId: userId,
      startDate,
      endDate,
      totalDays,
      totalPrice: String(totalPrice),
      depositPaid: false,
      status: "pending",
      notes,
    }).returning();

    const [renter] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);

    // Notify equipment owner
    await sendNotification(
      equip.ownerId,
      "rental_request",
      "New Rental Request",
      `${renter?.name ?? "A researcher"} has requested to rent your ${equip.title} from ${startDate} to ${endDate}.`,
      `/owner-dashboard`,
    );

    return res.status(201).json(formatRental(rental, equip, renter));
  } catch (err) {
    logger.error({ err }, "POST /rentals failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/rentals/:id
router.get("/rentals/:id", requireAuth, async (req, res) => {
  try {
    const id = parseInt(req.params.id);
    if (isNaN(id)) return res.status(400).json({ error: "Invalid id" });

    const [rental] = await db.select().from(rentalsTable).where(eq(rentalsTable.id, id)).limit(1);
    if (!rental) return res.status(404).json({ error: "Not found" });

    const [equip] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, rental.equipmentId)).limit(1);
    const [renter] = await db.select().from(usersTable).where(eq(usersTable.id, rental.renterId)).limit(1);
    return res.json(formatRental(rental, equip, renter));
  } catch (err) {
    logger.error({ err }, "GET /rentals/:id failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

async function updateStatus(req: any, res: any, status: "approved" | "rejected" | "completed") {
  const id = parseInt(req.params.id);
  if (isNaN(id)) return res.status(400).json({ error: "Invalid id" });

  const [rental] = await db.select().from(rentalsTable).where(eq(rentalsTable.id, id)).limit(1);
  if (!rental) return res.status(404).json({ error: "Not found" });

  const userId = getAuthUserId(req)!;
  const [equip] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, rental.equipmentId)).limit(1);

  if (status === "completed") {
    if (rental.renterId !== userId && equip?.ownerId !== userId) {
      return res.status(403).json({ error: "Forbidden" });
    }
  } else {
    if (!equip || equip.ownerId !== userId) return res.status(403).json({ error: "Forbidden" });
  }

  const [updated] = await db.update(rentalsTable)
    .set({ status, updatedAt: new Date() })
    .where(eq(rentalsTable.id, id))
    .returning();

  const [renter] = await db.select().from(usersTable).where(eq(usersTable.id, updated.renterId)).limit(1);

  // Notify renter
  if (status === "approved") {
    await sendNotification(
      updated.renterId,
      "rental_approved",
      "Rental Request Approved! 🎉",
      `Your request for ${equip?.title} has been approved. Rental starts ${updated.startDate}.`,
      `/dashboard`,
    );
  } else if (status === "rejected") {
    await sendNotification(
      updated.renterId,
      "rental_rejected",
      "Rental Request Declined",
      `Your request for ${equip?.title} was not approved. Try reaching out to the owner for more info.`,
      `/browse`,
    );
  } else if (status === "completed") {
    // Notify both parties to leave a review
    await sendNotification(
      updated.renterId,
      "review_reminder",
      "Leave a Review",
      `How was your experience renting ${equip?.title}? Share your feedback to help the community.`,
      `/equipment/${equip?.id}`,
    );
    if (equip?.ownerId) {
      await sendNotification(
        equip.ownerId,
        "review_reminder",
        "Your rental is complete",
        `${renter?.name ?? "A researcher"} has finished renting your ${equip.title}. Consider leaving a review.`,
        `/owner-dashboard`,
      );
    }
  }

  return res.json(formatRental(updated, equip, renter));
}

router.patch("/rentals/:id/approve", requireAuth, (req, res) => updateStatus(req, res, "approved"));
router.patch("/rentals/:id/reject", requireAuth, (req, res) => updateStatus(req, res, "rejected"));
router.patch("/rentals/:id/complete", requireAuth, (req, res) => updateStatus(req, res, "completed"));

export default router;
