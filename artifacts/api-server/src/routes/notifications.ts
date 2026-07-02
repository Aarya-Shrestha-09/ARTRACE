import { Router } from "express";
import { db, notificationsTable, usersTable, rentalsTable, equipmentTable, reviewsTable } from "@workspace/db";
import { eq, and, desc, sql, count } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { logger } from "../lib/logger";

const router = Router();

// GET /api/notifications
router.get("/notifications", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const items = await db
      .select()
      .from(notificationsTable)
      .where(eq(notificationsTable.userId, userId))
      .orderBy(desc(notificationsTable.createdAt))
      .limit(50);
    return res.json(items.map(formatNotification));
  } catch (err) {
    logger.error({ err }, "GET /notifications failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/notifications/unread-count
router.get("/notifications/unread-count", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const [row] = await db
      .select({ count: sql<number>`count(*)` })
      .from(notificationsTable)
      .where(and(eq(notificationsTable.userId, userId), eq(notificationsTable.read, false)));
    return res.json({ count: Number(row?.count ?? 0) });
  } catch (err) {
    logger.error({ err }, "GET /notifications/unread-count failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// PATCH /api/notifications/:id/read
router.patch("/notifications/:id/read", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    await db
      .update(notificationsTable)
      .set({ read: true })
      .where(and(eq(notificationsTable.id, Number(req.params.id)), eq(notificationsTable.userId, userId)));
    return res.json({ ok: true });
  } catch (err) {
    logger.error({ err }, "PATCH /notifications/:id/read failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// PATCH /api/notifications/read-all
router.patch("/notifications/read-all", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    await db
      .update(notificationsTable)
      .set({ read: true })
      .where(eq(notificationsTable.userId, userId));
    return res.json({ ok: true });
  } catch (err) {
    logger.error({ err }, "PATCH /notifications/read-all failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/users/me/trust-score — compute dynamic trust score
router.get("/users/me/trust-score", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;

    const [user] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    if (!user) return res.status(404).json({ error: "User not found" });

    const rentals = await db.select().from(rentalsTable).where(eq(rentalsTable.renterId, userId));

    const completedRentals = rentals.filter(r => r.status === "completed").length;

    const [reviewRow] = await db
      .select({ avg: sql<number>`avg(${reviewsTable.overallRating})`, cnt: sql<number>`count(*)` })
      .from(reviewsTable)
      .where(eq(reviewsTable.reviewerId, userId));
    const avgRating = reviewRow?.avg ? parseFloat(String(reviewRow.avg)) : null;
    const reviewCount = Number(reviewRow?.cnt ?? 0);

    const accountAgeDays = Math.floor((Date.now() - new Date(user.createdAt).getTime()) / (1000 * 60 * 60 * 24));

    // Score components (each out of stated max, total out of 100)
    const components = [
      {
        key: "email_verified",
        label: "Email Verified",
        description: "Account email is confirmed",
        score: 10,
        max: 10,
        achieved: true,
        icon: "mail",
      },
      {
        key: "institution_verified",
        label: "Institution Verified",
        description: "Affiliated with a verified research institution",
        score: user.institutionVerified ? 20 : (user.institution ? 5 : 0),
        max: 20,
        achieved: user.institutionVerified ?? false,
        icon: "building",
      },
      {
        key: "identity_verified",
        label: "Identity Verified",
        description: "Government ID verified",
        score: user.identityVerified ? 20 : 0,
        max: 20,
        achieved: user.identityVerified ?? false,
        icon: "shield",
      },
      {
        key: "completed_rentals",
        label: "Completed Rentals",
        description: `${completedRentals} completed rental${completedRentals !== 1 ? "s" : ""}`,
        score: Math.min(completedRentals * 3, 20),
        max: 20,
        achieved: completedRentals > 0,
        icon: "package",
      },
      {
        key: "positive_reviews",
        label: "Positive Reviews",
        description: avgRating ? `Avg rating ${avgRating.toFixed(1)}/5 from ${reviewCount} review${reviewCount !== 1 ? "s" : ""}` : "No reviews yet",
        score: avgRating ? Math.round(((avgRating - 1) / 4) * 15) : 0,
        max: 15,
        achieved: (avgRating ?? 0) >= 4,
        icon: "star",
      },
      {
        key: "account_age",
        label: "Account Established",
        description: `Member for ${accountAgeDays} day${accountAgeDays !== 1 ? "s" : ""}`,
        score: Math.min(Math.floor(accountAgeDays / 30) * 1, 5),
        max: 5,
        achieved: accountAgeDays >= 30,
        icon: "clock",
      },
      {
        key: "response_rate",
        label: "Response Rate",
        description: user.responseRate ? `${user.responseRate}% response rate` : "N/A",
        score: user.responseRate ? Math.round((parseFloat(String(user.responseRate)) / 100) * 10) : 5,
        max: 10,
        achieved: parseFloat(String(user.responseRate ?? "100")) >= 80,
        icon: "message-circle",
      },
    ];

    const total = components.reduce((sum, c) => sum + c.score, 0);
    const maxPossible = components.reduce((sum, c) => sum + c.max, 0);

    let level: string;
    let levelColor: string;
    if (total >= 80) { level = "Trusted Expert"; levelColor = "emerald"; }
    else if (total >= 60) { level = "Established Researcher"; levelColor = "blue"; }
    else if (total >= 35) { level = "Active Member"; levelColor = "amber"; }
    else { level = "New Member"; levelColor = "gray"; }

    return res.json({ total, maxPossible, level, levelColor, components });
  } catch (err) {
    logger.error({ err }, "GET /users/me/trust-score failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/users/:id/trust-score — public trust score
router.get("/users/:id/trust-score", async (req, res) => {
  try {
    const userId = req.params.id;

    const [user] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    if (!user) return res.status(404).json({ error: "User not found" });

    const rentals = await db.select().from(rentalsTable).where(eq(rentalsTable.renterId, userId));
    const completedRentals = rentals.filter(r => r.status === "completed").length;

    const [reviewRow] = await db
      .select({ avg: sql<number>`avg(${reviewsTable.overallRating})`, cnt: sql<number>`count(*)` })
      .from(reviewsTable)
      .where(eq(reviewsTable.reviewerId, userId));
    const avgRating = reviewRow?.avg ? parseFloat(String(reviewRow.avg)) : null;
    const reviewCount = Number(reviewRow?.cnt ?? 0);

    const accountAgeDays = Math.floor((Date.now() - new Date(user.createdAt).getTime()) / (1000 * 60 * 60 * 24));

    const score =
      10 + // email always verified
      (user.institutionVerified ? 20 : (user.institution ? 5 : 0)) +
      (user.identityVerified ? 20 : 0) +
      Math.min(completedRentals * 3, 20) +
      (avgRating ? Math.round(((avgRating - 1) / 4) * 15) : 0) +
      Math.min(Math.floor(accountAgeDays / 30), 5) +
      (user.responseRate ? Math.round((parseFloat(String(user.responseRate)) / 100) * 10) : 5);

    let level: string;
    if (score >= 80) level = "Trusted Expert";
    else if (score >= 60) level = "Established Researcher";
    else if (score >= 35) level = "Active Member";
    else level = "New Member";

    return res.json({
      total: score,
      maxPossible: 100,
      level,
      institutionVerified: user.institutionVerified,
      identityVerified: user.identityVerified,
      completedRentals,
      avgRating,
      reviewCount,
    });
  } catch (err) {
    logger.error({ err }, "GET /users/:id/trust-score failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

function formatNotification(n: any) {
  return {
    id: n.id,
    userId: n.userId,
    type: n.type,
    title: n.title,
    body: n.body,
    link: n.link,
    read: n.read,
    createdAt: n.createdAt?.toISOString?.() ?? n.createdAt,
  };
}

export default router;
