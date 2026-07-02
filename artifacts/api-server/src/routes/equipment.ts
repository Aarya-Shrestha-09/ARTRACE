import { Router } from "express";
import { db, usersTable, equipmentTable, reviewsTable, rentalsTable, favoritesTable } from "@workspace/db";
import { eq, desc, asc, sql, and, gte, lte, inArray, ilike, or, isNotNull } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { formatUser } from "./users";
import { logger } from "../lib/logger";

const router = Router();

// ── Coordinate fuzzing for privacy ────────────────────────────────────────────
const FUZZ_APPROXIMATE = 0.005;   // ~500m random offset
const FUZZ_INSTITUTION = 0.01;    // ~1km random offset

function fuzzCoordinate(value: number, fuzzFactor: number): number {
  return value + (Math.random() - 0.5) * 2 * fuzzFactor;
}

function getFuzzedCoordinates(
  lat: string | null,
  lng: string | null,
  visibility: string,
  hasApprovedBooking: boolean,
): { latitude: number | null; longitude: number | null; locationVisibility: string } {
  if (!lat || !lng) return { latitude: null, longitude: null, locationVisibility: visibility };
  const latNum = parseFloat(lat);
  const lngNum = parseFloat(lng);
  if (isNaN(latNum) || isNaN(lngNum)) return { latitude: null, longitude: null, locationVisibility: visibility };

  if (hasApprovedBooking || visibility === "exact") {
    return { latitude: latNum, longitude: lngNum, locationVisibility: hasApprovedBooking ? "exact" : visibility };
  }
  const fuzz = visibility === "institution" ? FUZZ_INSTITUTION : FUZZ_APPROXIMATE;
  return {
    latitude: fuzzCoordinate(latNum, fuzz),
    longitude: fuzzCoordinate(lngNum, fuzz),
    locationVisibility: visibility,
  };
}

// Estimated drive time: ~1.4x straight-line distance at 35mph average
function estimateDriveTime(distanceMiles: number): number {
  return Math.round((distanceMiles * 1.4) / 35 * 60);
}

function formatEquipment(
  e: any,
  owner?: any,
  avgRating?: number | null,
  reviewCount?: number,
  opts?: { distance?: number; hasApprovedBooking?: boolean },
) {
  // Mask serial number: show last 4 chars only (e.g. "****-7843")
  const maskedSerial = e.serialNumber
    ? `****-${String(e.serialNumber).slice(-4)}`
    : null;

  const coords = getFuzzedCoordinates(
    e.latitude, e.longitude,
    e.locationVisibility ?? "approximate",
    opts?.hasApprovedBooking ?? false,
  );

  const distance = opts?.distance ?? null;
  const estimatedDriveTime = distance != null ? estimateDriveTime(distance) : null;

  return {
    id: e.id,
    ownerId: e.ownerId,
    owner: owner ? formatUser(owner) : undefined,
    title: e.title,
    manufacturer: e.manufacturer,
    modelNumber: e.modelNumber,
    category: e.category,
    description: e.description,
    condition: e.condition,
    purchaseYear: e.purchaseYear,
    calibrationStatus: e.calibrationStatus,
    accessories: e.accessories,
    requiredTraining: e.requiredTraining,
    serialNumber: maskedSerial,
    lastMaintenanceDate: e.lastMaintenanceDate,
    dailyRate: parseFloat(e.dailyRate),
    weeklyRate: e.weeklyRate ? parseFloat(e.weeklyRate) : null,
    monthlyRate: e.monthlyRate ? parseFloat(e.monthlyRate) : null,
    depositAmount: parseFloat(e.depositAmount),
    shippingAvailable: e.shippingAvailable,
    pickupAvailable: e.pickupAvailable,
    location: e.location,
    latitude: coords.latitude,
    longitude: coords.longitude,
    locationVisibility: coords.locationVisibility,
    researchDiscipline: e.researchDiscipline ?? null,
    availableFrom: e.availableFrom ?? null,
    availableTo: e.availableTo ?? null,
    imageUrls: e.imageUrls ?? [],
    verified: e.verified,
    ownershipVerified: e.ownershipVerified ?? false,
    safetyCertified: e.safetyCertified ?? false,
    verifiedOwner: e.verifiedOwner ?? (owner?.verified ?? false),
    avgRating: avgRating ?? null,
    reviewCount: reviewCount ?? 0,
    distance: distance != null ? Math.round(distance * 10) / 10 : null,
    estimatedDriveTime,
    createdAt: e.createdAt?.toISOString?.() ?? e.createdAt,
  };
}

// GET /api/equipment
router.get("/equipment", async (req, res) => {
  try {
    const { category, search, minPrice, maxPrice, available, verified, shipping, limit = 20, offset = 0 } = req.query;

    let conditions: any[] = [];
    if (category) conditions.push(eq(equipmentTable.category, String(category)));
    if (search) conditions.push(or(
      ilike(equipmentTable.title, `%${search}%`),
      ilike(equipmentTable.description, `%${search}%`),
      ilike(equipmentTable.manufacturer, `%${search}%`),
    ));
    if (minPrice) conditions.push(gte(equipmentTable.dailyRate, String(minPrice)));
    if (maxPrice) conditions.push(lte(equipmentTable.dailyRate, String(maxPrice)));
    if (verified === "true" || req.query.verifiedOwner === "true") conditions.push(eq(equipmentTable.verified, true));
    if (shipping === "true" || req.query.shippingAvailable === "true") conditions.push(eq(equipmentTable.shippingAvailable, true));

    const items = await db.select().from(equipmentTable)
      .where(conditions.length ? and(...conditions) : undefined)
      .orderBy(desc(equipmentTable.createdAt))
      .limit(Number(limit))
      .offset(Number(offset));

    const ownerIds = [...new Set(items.map(i => i.ownerId))];
    const owners = ownerIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, ownerIds))
      : [];
    const ownerMap = Object.fromEntries(owners.map(o => [o.id, o]));

    const equipmentIds = items.map(i => i.id);
    const ratings = equipmentIds.length
      ? await db.select({
          equipmentId: reviewsTable.equipmentId,
          avg: sql<number>`avg(${reviewsTable.overallRating})`,
          count: sql<number>`count(*)`,
        }).from(reviewsTable).where(inArray(reviewsTable.equipmentId, equipmentIds))
          .groupBy(reviewsTable.equipmentId)
      : [];
    const ratingMap = Object.fromEntries(ratings.map(r => [r.equipmentId, r]));

    return res.json(items.map(e => formatEquipment(
      e,
      ownerMap[e.ownerId],
      ratingMap[e.id] ? parseFloat(String(ratingMap[e.id].avg)) : null,
      ratingMap[e.id] ? Number(ratingMap[e.id].count) : 0,
    )));
  } catch (err) {
    logger.error({ err }, "GET /equipment failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/equipment/nearby — Geospatial search with Haversine distance
router.get("/equipment/nearby", async (req, res) => {
  try {
    const {
      lat, lng, radius = "25", category, search, minPrice, maxPrice,
      verified, shipping, pickup, calibrated, discipline, institution,
      sort = "distance", limit = "20", offset = "0", bounds,
    } = req.query;

    const userLat = parseFloat(String(lat));
    const userLng = parseFloat(String(lng));

    if (isNaN(userLat) || isNaN(userLng)) {
      return res.status(400).json({ error: "lat and lng are required numeric query parameters" });
    }

    const radiusMiles = parseFloat(String(radius));
    const lim = Math.min(Number(limit), 100);
    const off = Number(offset);

    // Haversine distance formula in SQL (returns miles)
    const distanceExpr = sql<number>`(
      3959 * acos(
        cos(radians(${userLat})) * cos(radians(CAST(${equipmentTable.latitude} AS double precision)))
        * cos(radians(CAST(${equipmentTable.longitude} AS double precision)) - radians(${userLng}))
        + sin(radians(${userLat})) * sin(radians(CAST(${equipmentTable.latitude} AS double precision)))
      )
    )`;

    let conditions: any[] = [
      isNotNull(equipmentTable.latitude),
      isNotNull(equipmentTable.longitude),
    ];

    // Bounds-based search ("search this area")
    if (bounds) {
      const [swLat, swLng, neLat, neLng] = String(bounds).split(",").map(Number);
      if ([swLat, swLng, neLat, neLng].every(v => !isNaN(v))) {
        conditions.push(gte(sql`CAST(${equipmentTable.latitude} AS double precision)`, swLat));
        conditions.push(lte(sql`CAST(${equipmentTable.latitude} AS double precision)`, neLat));
        conditions.push(gte(sql`CAST(${equipmentTable.longitude} AS double precision)`, swLng));
        conditions.push(lte(sql`CAST(${equipmentTable.longitude} AS double precision)`, neLng));
      }
    } else if (radiusMiles < 10000) {
      // Radius filter — use a bounding box pre-filter for performance
      const latDelta = radiusMiles / 69;
      const lngDelta = radiusMiles / (69 * Math.cos(userLat * Math.PI / 180));
      conditions.push(gte(sql`CAST(${equipmentTable.latitude} AS double precision)`, userLat - latDelta));
      conditions.push(lte(sql`CAST(${equipmentTable.latitude} AS double precision)`, userLat + latDelta));
      conditions.push(gte(sql`CAST(${equipmentTable.longitude} AS double precision)`, userLng - lngDelta));
      conditions.push(lte(sql`CAST(${equipmentTable.longitude} AS double precision)`, userLng + lngDelta));
    }

    // Additional filters
    if (category) conditions.push(eq(equipmentTable.category, String(category)));
    if (search) conditions.push(or(
      ilike(equipmentTable.title, `%${search}%`),
      ilike(equipmentTable.description, `%${search}%`),
      ilike(equipmentTable.manufacturer, `%${search}%`),
    ));
    if (minPrice) conditions.push(gte(equipmentTable.dailyRate, String(minPrice)));
    if (maxPrice) conditions.push(lte(equipmentTable.dailyRate, String(maxPrice)));
    if (verified === "true") conditions.push(eq(equipmentTable.verified, true));
    if (shipping === "true") conditions.push(eq(equipmentTable.shippingAvailable, true));
    if (pickup === "true") conditions.push(eq(equipmentTable.pickupAvailable, true));
    if (calibrated === "true") conditions.push(eq(equipmentTable.calibrationStatus, "current"));
    if (discipline) conditions.push(ilike(equipmentTable.researchDiscipline, `%${discipline}%`));
    if (institution) conditions.push(ilike(equipmentTable.location, `%${institution}%`));

    // Sort order
    let orderClause;
    switch (sort) {
      case "price_asc": orderClause = asc(equipmentTable.dailyRate); break;
      case "price_desc": orderClause = desc(equipmentTable.dailyRate); break;
      case "rating": orderClause = desc(sql`coalesce((SELECT avg(overall_rating) FROM reviews WHERE reviews.equipment_id = equipment.id), 0)`); break;
      case "newest": orderClause = desc(equipmentTable.createdAt); break;
      default: orderClause = asc(distanceExpr); break; // distance
    }

    const items = await db.select({
      equipment: equipmentTable,
      distance: distanceExpr.as("distance"),
    }).from(equipmentTable)
      .where(and(...conditions))
      .orderBy(orderClause)
      .limit(lim)
      .offset(off);

    // Filter by exact Haversine radius (the bounding box is a rough pre-filter)
    const filtered = radiusMiles < 10000 && !bounds
      ? items.filter(i => i.distance <= radiusMiles)
      : items;

    // Batch-load owners and ratings
    const ownerIds = [...new Set(filtered.map(i => i.equipment.ownerId))];
    const owners = ownerIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, ownerIds))
      : [];
    const ownerMap = Object.fromEntries(owners.map(o => [o.id, o]));

    const equipmentIds = filtered.map(i => i.equipment.id);
    const ratings = equipmentIds.length
      ? await db.select({
          equipmentId: reviewsTable.equipmentId,
          avg: sql<number>`avg(${reviewsTable.overallRating})`,
          count: sql<number>`count(*)`,
        }).from(reviewsTable).where(inArray(reviewsTable.equipmentId, equipmentIds))
          .groupBy(reviewsTable.equipmentId)
      : [];
    const ratingMap = Object.fromEntries(ratings.map(r => [r.equipmentId, r]));

    const result = filtered.map(i => formatEquipment(
      i.equipment,
      ownerMap[i.equipment.ownerId],
      ratingMap[i.equipment.id] ? parseFloat(String(ratingMap[i.equipment.id].avg)) : null,
      ratingMap[i.equipment.id] ? Number(ratingMap[i.equipment.id].count) : 0,
      { distance: i.distance },
    ));

    return res.json({
      items: result,
      total: filtered.length,
      hasMore: items.length === lim,
    });
  } catch (err) {
    logger.error({ err }, "GET /equipment/nearby failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/equipment/featured
router.get("/equipment/featured", async (req, res) => {
  try {
    const items = await db.select().from(equipmentTable)
      .where(eq(equipmentTable.verified, true))
      .orderBy(desc(equipmentTable.createdAt))
      .limit(8);

    const ownerIds = [...new Set(items.map(i => i.ownerId))];
    const owners = ownerIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, ownerIds))
      : [];
    const ownerMap = Object.fromEntries(owners.map(o => [o.id, o]));

    return res.json(items.map(e => formatEquipment(e, ownerMap[e.ownerId], null, 0)));
  } catch (err) {
    logger.error({ err }, "GET /equipment/featured failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/equipment/:id
router.get("/equipment/:id", async (req, res) => {
  try {
    const id = parseInt(req.params.id);
    if (isNaN(id)) return res.status(400).json({ error: "Invalid id" });

    const [item] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, id)).limit(1);
    if (!item) return res.status(404).json({ error: "Not found" });

    const [owner] = await db.select().from(usersTable).where(eq(usersTable.id, item.ownerId)).limit(1);

    const [ratingRow] = await db.select({
      avg: sql<number>`avg(${reviewsTable.overallRating})`,
      count: sql<number>`count(*)`,
    }).from(reviewsTable).where(eq(reviewsTable.equipmentId, id));

    return res.json(formatEquipment(
      item, owner,
      ratingRow?.avg ? parseFloat(String(ratingRow.avg)) : null,
      ratingRow?.count ? Number(ratingRow.count) : 0,
    ));
  } catch (err) {
    logger.error({ err }, "GET /equipment/:id failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/equipment
router.post("/equipment", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { title, manufacturer, modelNumber, category, description, condition, purchaseYear,
            calibrationStatus, accessories, dailyRate, weeklyRate, monthlyRate, depositAmount,
            shippingAvailable, pickupAvailable, location, requiredTraining, imageUrls,
            latitude, longitude, locationVisibility, researchDiscipline, availableFrom, availableTo } = req.body;

    const [created] = await db.insert(equipmentTable).values({
      ownerId: userId,
      title,
      manufacturer,
      modelNumber,
      category,
      description,
      condition,
      purchaseYear,
      calibrationStatus,
      accessories,
      dailyRate: String(dailyRate),
      weeklyRate: weeklyRate ? String(weeklyRate) : null,
      monthlyRate: monthlyRate ? String(monthlyRate) : null,
      depositAmount: String(depositAmount),
      shippingAvailable: shippingAvailable ?? false,
      pickupAvailable: pickupAvailable ?? true,
      location,
      latitude: latitude != null ? String(latitude) : null,
      longitude: longitude != null ? String(longitude) : null,
      locationVisibility: locationVisibility ?? "approximate",
      researchDiscipline,
      availableFrom,
      availableTo,
      requiredTraining,
      imageUrls: imageUrls ?? [],
      verified: false,
    }).returning();

    const [owner] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    return res.status(201).json(formatEquipment(created, owner, null, 0));
  } catch (err) {
    logger.error({ err }, "POST /equipment failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// PATCH /api/equipment/:id
router.patch("/equipment/:id", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const id = parseInt(req.params.id);
    if (isNaN(id)) return res.status(400).json({ error: "Invalid id" });

    const [item] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, id)).limit(1);
    if (!item) return res.status(404).json({ error: "Not found" });
    if (item.ownerId !== userId) return res.status(403).json({ error: "Forbidden" });

    const updates: any = { updatedAt: new Date() };
    const fields = ["title","manufacturer","modelNumber","category","description","condition",
                    "purchaseYear","calibrationStatus","accessories","shippingAvailable",
                    "pickupAvailable","location","requiredTraining","imageUrls",
                    "locationVisibility","researchDiscipline","availableFrom","availableTo"];
    for (const f of fields) if (req.body[f] !== undefined) updates[f] = req.body[f];
    for (const f of ["dailyRate","weeklyRate","monthlyRate","depositAmount","latitude","longitude"]) {
      if (req.body[f] !== undefined) updates[f] = req.body[f] != null ? String(req.body[f]) : null;
    }

    const [updated] = await db.update(equipmentTable).set(updates).where(eq(equipmentTable.id, id)).returning();
    const [owner] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    return res.json(formatEquipment(updated, owner, null, 0));
  } catch (err) {
    logger.error({ err }, "PATCH /equipment/:id failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// DELETE /api/equipment/:id
router.delete("/equipment/:id", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const id = parseInt(req.params.id);
    if (isNaN(id)) return res.status(400).json({ error: "Invalid id" });

    const [item] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, id)).limit(1);
    if (!item) return res.status(404).json({ error: "Not found" });
    if (item.ownerId !== userId) return res.status(403).json({ error: "Forbidden" });

    await db.delete(equipmentTable).where(eq(equipmentTable.id, id));
    return res.status(204).send();
  } catch (err) {
    logger.error({ err }, "DELETE /equipment/:id failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/equipment/:id/availability
router.get("/equipment/:id/availability", async (req, res) => {
  try {
    const id = parseInt(req.params.id);
    if (isNaN(id)) return res.status(400).json({ error: "Invalid id" });

    const activeRentals = await db.select().from(rentalsTable)
      .where(and(
        eq(rentalsTable.equipmentId, id),
        inArray(rentalsTable.status, ["approved", "active"]),
      ));

    const blocked: { date: string; reason: string }[] = [];
    for (const rental of activeRentals) {
      const start = new Date(rental.startDate);
      const end = new Date(rental.endDate);
      for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
        blocked.push({ date: d.toISOString().split("T")[0], reason: "booked" });
      }
    }
    return res.json(blocked);
  } catch (err) {
    logger.error({ err }, "GET /equipment/:id/availability failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/equipment/:id/reviews
router.get("/equipment/:id/reviews", async (req, res) => {
  try {
    const id = parseInt(req.params.id);
    const reviews = await db.select().from(reviewsTable).where(eq(reviewsTable.equipmentId, id)).orderBy(desc(reviewsTable.createdAt));
    const reviewerIds = [...new Set(reviews.map(r => r.reviewerId))];
    const reviewers = reviewerIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, reviewerIds))
      : [];
    const reviewerMap = Object.fromEntries(reviewers.map(u => [u.id, u]));

    return res.json(reviews.map(r => ({
      id: r.id,
      equipmentId: r.equipmentId,
      rentalId: r.rentalId,
      reviewerId: r.reviewerId,
      reviewer: reviewerMap[r.reviewerId] ? formatUser(reviewerMap[r.reviewerId]) : undefined,
      accuracyRating: r.accuracyRating,
      conditionRating: r.conditionRating,
      communicationRating: r.communicationRating,
      overallRating: r.overallRating,
      comment: r.comment,
      createdAt: r.createdAt?.toISOString?.() ?? r.createdAt,
    })));
  } catch (err) {
    logger.error({ err }, "GET /equipment/:id/reviews failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/equipment/:id/reviews
router.post("/equipment/:id/reviews", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const equipmentId = parseInt(req.params.id);
    const { rentalId, accuracyRating, conditionRating, communicationRating, overallRating, comment } = req.body;

    const [created] = await db.insert(reviewsTable).values({
      equipmentId,
      rentalId,
      reviewerId: userId,
      accuracyRating,
      conditionRating,
      communicationRating,
      overallRating,
      comment,
    }).returning();

    const [reviewer] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    return res.status(201).json({
      ...created,
      reviewer: reviewer ? formatUser(reviewer) : undefined,
      createdAt: created.createdAt?.toISOString?.() ?? created.createdAt,
    });
  } catch (err) {
    logger.error({ err }, "POST /equipment/:id/reviews failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
