import { Router } from "express";
import { db, transactionsTable, payoutsTable, rentalsTable, equipmentTable, usersTable, notificationsTable } from "@workspace/db";
import { eq, desc, and, sql } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { calculatePricing } from "../services/pricing";
import { logger } from "../lib/logger";

const router = Router();

// GET /api/pricing/calculate — calculate price breakdown before checkout
router.get("/pricing/calculate", async (req, res) => {
  try {
    const { equipmentId, startDate, endDate, shipping } = req.query;
    if (!equipmentId || !startDate || !endDate) {
      return res.status(400).json({ error: "equipmentId, startDate, endDate required" });
    }

    const [equip] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, Number(equipmentId))).limit(1);
    if (!equip) return res.status(404).json({ error: "Equipment not found" });

    const start = new Date(String(startDate));
    const end = new Date(String(endDate));
    const totalDays = Math.max(1, Math.ceil((end.getTime() - start.getTime()) / (1000 * 60 * 60 * 24)));

    const breakdown = calculatePricing({
      dailyRate: parseFloat(equip.dailyRate),
      weeklyRate: equip.weeklyRate ? parseFloat(equip.weeklyRate) : null,
      monthlyRate: equip.monthlyRate ? parseFloat(equip.monthlyRate) : null,
      depositAmount: parseFloat(equip.depositAmount),
      totalDays,
      shippingRequested: shipping === "true",
    });

    return res.json({ ...breakdown, equipmentId: equip.id, startDate, endDate, totalDays });
  } catch (err) {
    logger.error({ err }, "GET /pricing/calculate failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/payments/checkout — initiate payment (mock; Stripe-ready)
router.post("/payments/checkout", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { rentalId, shippingRequested } = req.body;

    const [rental] = await db.select().from(rentalsTable).where(eq(rentalsTable.id, rentalId)).limit(1);
    if (!rental) return res.status(404).json({ error: "Rental not found" });
    if (rental.renterId !== userId) return res.status(403).json({ error: "Forbidden" });

    const [equip] = await db.select().from(equipmentTable).where(eq(equipmentTable.id, rental.equipmentId)).limit(1);
    if (!equip) return res.status(404).json({ error: "Equipment not found" });

    const totalDays = rental.totalDays;
    const breakdown = calculatePricing({
      dailyRate: parseFloat(equip.dailyRate),
      weeklyRate: equip.weeklyRate ? parseFloat(equip.weeklyRate) : null,
      monthlyRate: equip.monthlyRate ? parseFloat(equip.monthlyRate) : null,
      depositAmount: parseFloat(equip.depositAmount),
      totalDays,
      shippingRequested: shippingRequested ?? false,
    });

    // Check if transaction already exists
    const existing = await db.select().from(transactionsTable).where(eq(transactionsTable.rentalId, rentalId)).limit(1);
    if (existing.length) {
      return res.status(409).json({ error: "Transaction already exists for this rental", transactionId: existing[0].id });
    }

    // In production: create Stripe PaymentIntent here
    // const paymentIntent = await stripe.paymentIntents.create({ amount: Math.round(breakdown.total * 100), currency: 'usd', ... });
    const mockStripeId = `pi_mock_${Date.now()}`;

    const [txn] = await db.insert(transactionsTable).values({
      rentalId,
      renterId: userId,
      ownerId: equip.ownerId,
      subtotal: String(breakdown.subtotal),
      depositAmount: String(breakdown.depositAmount),
      platformFee: String(breakdown.platformFee),
      processingFee: String(breakdown.processingFee),
      shippingFee: String(breakdown.shippingFee),
      taxAmount: String(breakdown.taxAmount),
      totalAmount: String(breakdown.total),
      status: "authorized",
      stripePaymentIntentId: mockStripeId,
    }).returning();

    // Mark rental as approved & active (in production, wait for Stripe webhook)
    await db.update(rentalsTable).set({ status: "approved", depositPaid: true }).where(eq(rentalsTable.id, rentalId));

    // Notify owner
    await db.insert(notificationsTable).values({
      userId: equip.ownerId,
      type: "payment_received",
      title: "Payment Received",
      body: `Payment of $${breakdown.total.toFixed(2)} received for ${equip.title}. Rental starts ${rental.startDate}.`,
      link: "/owner-dashboard",
    }).catch(() => {});

    // Notify renter
    await db.insert(notificationsTable).values({
      userId,
      type: "payment_confirmed",
      title: "Booking Confirmed! 🎉",
      body: `Your booking for ${equip.title} is confirmed. Payment of $${breakdown.total.toFixed(2)} processed.`,
      link: "/dashboard",
    }).catch(() => {});

    return res.status(201).json({
      transactionId: txn.id,
      status: txn.status,
      breakdown,
      stripeClientSecret: null, // would be paymentIntent.client_secret in production
    });
  } catch (err) {
    logger.error({ err }, "POST /payments/checkout failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/payments/transactions — list my transactions (as renter or owner)
router.get("/payments/transactions", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { role } = req.query;

    const condition = role === "owner"
      ? eq(transactionsTable.ownerId, userId)
      : role === "renter"
      ? eq(transactionsTable.renterId, userId)
      : sql`${transactionsTable.renterId} = ${userId} OR ${transactionsTable.ownerId} = ${userId}`;

    const txns = await db.select().from(transactionsTable)
      .where(condition)
      .orderBy(desc(transactionsTable.createdAt))
      .limit(50);

    const rentalIds = [...new Set(txns.map(t => t.rentalId))];
    const equipIds: number[] = [];
    const rentals = rentalIds.length
      ? await db.select().from(rentalsTable).where(sql`${rentalsTable.id} = ANY(ARRAY[${sql.raw(rentalIds.join(","))}]::int[])`)
      : [];
    rentals.forEach(r => equipIds.push(r.equipmentId));
    const equips = equipIds.length
      ? await db.select({ id: equipmentTable.id, title: equipmentTable.title }).from(equipmentTable)
          .where(sql`${equipmentTable.id} = ANY(ARRAY[${sql.raw(equipIds.join(","))}]::int[])`)
      : [];
    const rentalMap = Object.fromEntries(rentals.map(r => [r.id, r]));
    const equipMap = Object.fromEntries(equips.map(e => [e.id, e]));

    return res.json(txns.map(t => ({
      id: t.id,
      rentalId: t.rentalId,
      equipmentTitle: equipMap[rentalMap[t.rentalId]?.equipmentId ?? 0]?.title ?? "Unknown",
      subtotal: parseFloat(t.subtotal),
      depositAmount: parseFloat(t.depositAmount),
      platformFee: parseFloat(t.platformFee),
      processingFee: parseFloat(t.processingFee),
      shippingFee: parseFloat(t.shippingFee),
      taxAmount: parseFloat(t.taxAmount),
      totalAmount: parseFloat(t.totalAmount),
      status: t.status,
      depositRefunded: t.depositRefunded,
      refundAmount: t.refundAmount ? parseFloat(t.refundAmount) : null,
      createdAt: t.createdAt?.toISOString?.() ?? t.createdAt,
    })));
  } catch (err) {
    logger.error({ err }, "GET /payments/transactions failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/payments/wallet — owner earnings summary
router.get("/payments/wallet", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;

    const txns = await db.select().from(transactionsTable)
      .where(eq(transactionsTable.ownerId, userId))
      .orderBy(desc(transactionsTable.createdAt));

    const totalEarned = txns
      .filter(t => ["released", "escrow", "captured"].includes(t.status))
      .reduce((s, t) => s + parseFloat(t.subtotal) - parseFloat(t.platformFee), 0);

    const pendingBalance = txns
      .filter(t => t.status === "escrow" || t.status === "authorized")
      .reduce((s, t) => s + parseFloat(t.subtotal) - parseFloat(t.platformFee), 0);

    const availableBalance = txns
      .filter(t => t.status === "released")
      .reduce((s, t) => s + parseFloat(t.subtotal) - parseFloat(t.platformFee), 0);

    const platformFeesTotal = txns.reduce((s, t) => s + parseFloat(t.platformFee), 0);

    // Monthly breakdown (last 6 months)
    const monthly: Record<string, { revenue: number; bookings: number }> = {};
    const now = new Date();
    for (let i = 5; i >= 0; i--) {
      const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      monthly[key] = { revenue: 0, bookings: 0 };
    }
    for (const t of txns) {
      const d = new Date(t.createdAt);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      if (monthly[key]) {
        monthly[key].revenue += parseFloat(t.subtotal) - parseFloat(t.platformFee);
        monthly[key].bookings += 1;
      }
    }

    return res.json({
      totalEarned: Math.round(totalEarned * 100) / 100,
      pendingBalance: Math.round(pendingBalance * 100) / 100,
      availableBalance: Math.round(availableBalance * 100) / 100,
      platformFeesTotal: Math.round(platformFeesTotal * 100) / 100,
      totalTransactions: txns.length,
      monthly: Object.entries(monthly).map(([month, data]) => ({ month, ...data })),
      recentTransactions: txns.slice(0, 10).map(t => ({
        id: t.id,
        rentalId: t.rentalId,
        amount: parseFloat(t.subtotal) - parseFloat(t.platformFee),
        status: t.status,
        createdAt: t.createdAt?.toISOString?.() ?? t.createdAt,
      })),
    });
  } catch (err) {
    logger.error({ err }, "GET /payments/wallet failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/payments/refund — issue a refund
router.post("/payments/refund", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { transactionId, amount, reason } = req.body;

    const [txn] = await db.select().from(transactionsTable).where(eq(transactionsTable.id, transactionId)).limit(1);
    if (!txn) return res.status(404).json({ error: "Transaction not found" });
    if (txn.ownerId !== userId && txn.renterId !== userId) return res.status(403).json({ error: "Forbidden" });

    const refundAmt = amount ?? parseFloat(txn.totalAmount);
    const isFullRefund = refundAmt >= parseFloat(txn.totalAmount);

    // In production: await stripe.refunds.create({ payment_intent: txn.stripePaymentIntentId, amount: Math.round(refundAmt * 100) });

    const [updated] = await db.update(transactionsTable).set({
      status: isFullRefund ? "refunded" : "partially_refunded",
      refundAmount: String(refundAmt),
      refundReason: reason ?? "Requested by user",
      updatedAt: new Date(),
    }).where(eq(transactionsTable.id, transactionId)).returning();

    // Notify renter
    await db.insert(notificationsTable).values({
      userId: txn.renterId,
      type: "refund_issued",
      title: "Refund Issued",
      body: `A refund of $${refundAmt.toFixed(2)} has been processed. It may take 3-5 business days to appear.`,
      link: "/dashboard",
    }).catch(() => {});

    return res.json({
      transactionId: updated.id,
      status: updated.status,
      refundAmount: parseFloat(updated.refundAmount!),
    });
  } catch (err) {
    logger.error({ err }, "POST /payments/refund failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/payments/invoice/:transactionId — download invoice as PDF
router.get("/payments/invoice/:transactionId", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const txnId = parseInt(req.params.transactionId);

    const [txn] = await db.select().from(transactionsTable).where(eq(transactionsTable.id, txnId)).limit(1);
    if (!txn) return res.status(404).json({ error: "Transaction not found" });
    if (txn.renterId !== userId && txn.ownerId !== userId) return res.status(403).json({ error: "Forbidden" });

    const [rental] = await db.select().from(rentalsTable).where(eq(rentalsTable.id, txn.rentalId)).limit(1);
    const [equip] = rental ? await db.select().from(equipmentTable).where(eq(equipmentTable.id, rental.equipmentId)).limit(1) : [null];
    const [renter] = await db.select().from(usersTable).where(eq(usersTable.id, txn.renterId)).limit(1);
    const [owner] = await db.select().from(usersTable).where(eq(usersTable.id, txn.ownerId)).limit(1);

    // Dynamic import to avoid bundling issues
    const PDFDocument = (await import("pdfkit")).default;
    const doc = new PDFDocument({ margin: 50, size: "A4" });

    res.setHeader("Content-Type", "application/pdf");
    res.setHeader("Content-Disposition", `attachment; filename="lablink-invoice-${txnId}.pdf"`);
    doc.pipe(res);

    // Header
    doc.fontSize(24).fillColor("#2563eb").text("LabLink", 50, 50);
    doc.fontSize(10).fillColor("#6b7280").text("The Research Equipment Marketplace", 50, 80);
    doc.moveDown(2);

    doc.fontSize(20).fillColor("#111827").text("Invoice", { align: "right" });
    doc.fontSize(10).fillColor("#6b7280")
      .text(`Invoice #: TXN-${txnId}`, { align: "right" })
      .text(`Date: ${new Date(txn.createdAt).toLocaleDateString()}`, { align: "right" })
      .text(`Status: ${txn.status.toUpperCase()}`, { align: "right" });

    doc.moveDown(2);
    doc.strokeColor("#e5e7eb").lineWidth(1).moveTo(50, doc.y).lineTo(550, doc.y).stroke();
    doc.moveDown();

    // Parties
    const y = doc.y;
    doc.fontSize(11).fillColor("#111827").font("Helvetica-Bold").text("From:", 50, y);
    doc.font("Helvetica").fillColor("#374151")
      .text(owner?.name ?? "Equipment Owner", 50, doc.y + 2)
      .text(owner?.institution ?? "", 50)
      .text(owner?.email ?? "", 50);

    doc.font("Helvetica-Bold").fillColor("#111827").text("To:", 320, y);
    doc.font("Helvetica").fillColor("#374151")
      .text(renter?.name ?? "Researcher", 320, y + 15)
      .text(renter?.institution ?? "", 320)
      .text(renter?.email ?? "", 320);

    doc.moveDown(4);

    // Equipment details
    doc.fontSize(12).font("Helvetica-Bold").fillColor("#111827").text("Rental Details");
    doc.moveDown(0.5);
    doc.strokeColor("#e5e7eb").lineWidth(1).moveTo(50, doc.y).lineTo(550, doc.y).stroke();
    doc.moveDown(0.5);

    const details = [
      ["Equipment", equip?.title ?? "N/A"],
      ["Manufacturer", equip?.manufacturer ?? "N/A"],
      ["Category", equip?.category ?? "N/A"],
      ["Rental Period", `${rental?.startDate} — ${rental?.endDate}`],
      ["Duration", `${rental?.totalDays} day(s)`],
    ];

    for (const [label, value] of details) {
      doc.font("Helvetica-Bold").fontSize(10).fillColor("#6b7280").text(label + ":", 50, doc.y, { continued: true, width: 140 });
      doc.font("Helvetica").fillColor("#111827").text(value, { align: "left" });
    }

    doc.moveDown();

    // Price breakdown
    doc.fontSize(12).font("Helvetica-Bold").fillColor("#111827").text("Payment Breakdown");
    doc.moveDown(0.5);
    doc.strokeColor("#e5e7eb").lineWidth(1).moveTo(50, doc.y).lineTo(550, doc.y).stroke();
    doc.moveDown(0.5);

    function lineItem(label: string, amount: number, bold = false) {
      doc.font(bold ? "Helvetica-Bold" : "Helvetica")
        .fontSize(10)
        .fillColor(bold ? "#111827" : "#374151")
        .text(label, 50, doc.y, { continued: true, width: 380 })
        .text(`$${amount.toFixed(2)}`, { align: "right" });
    }

    lineItem("Subtotal", parseFloat(txn.subtotal));
    lineItem("Platform Service Fee (5%)", parseFloat(txn.platformFee));
    lineItem("Payment Processing Fee", parseFloat(txn.processingFee));
    if (parseFloat(txn.shippingFee) > 0) lineItem("Shipping", parseFloat(txn.shippingFee));
    if (parseFloat(txn.taxAmount) > 0) lineItem("Tax", parseFloat(txn.taxAmount));
    lineItem("Security Deposit (refundable)", parseFloat(txn.depositAmount));

    doc.moveDown(0.5);
    doc.strokeColor("#2563eb").lineWidth(1).moveTo(50, doc.y).lineTo(550, doc.y).stroke();
    doc.moveDown(0.5);
    lineItem("TOTAL CHARGED", parseFloat(txn.totalAmount), true);

    if (txn.depositRefunded) {
      lineItem("Deposit Refunded", -parseFloat(txn.depositAmount));
    }

    doc.moveDown(2);
    doc.fontSize(9).fillColor("#9ca3af")
      .text("This is an automatically generated invoice from LabLink. For questions, contact support@lablink.io", { align: "center" })
      .text(`Transaction ID: ${txn.stripePaymentIntentId ?? `TXN-${txnId}`}`, { align: "center" });

    doc.end();
  } catch (err) {
    logger.error({ err }, "GET /payments/invoice failed");
    if (!res.headersSent) return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
