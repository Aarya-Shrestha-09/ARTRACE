import { Router } from "express";
import { db, messagesTable, usersTable, notificationsTable } from "@workspace/db";
import { eq, and, or, inArray, desc, sql } from "drizzle-orm";
import { requireAuth, getAuthUserId } from "../middlewares/requireAuth";
import { formatUser } from "./users";
import { logger } from "../lib/logger";

const router = Router();

// GET /api/messages — list conversations
router.get("/messages", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;

    const allMessages = await db.select().from(messagesTable)
      .where(or(eq(messagesTable.senderId, userId), eq(messagesTable.receiverId, userId)))
      .orderBy(desc(messagesTable.createdAt));

    const conversationMap = new Map<string, any>();
    for (const msg of allMessages) {
      const partnerId = msg.senderId === userId ? msg.receiverId : msg.senderId;
      if (!conversationMap.has(partnerId)) {
        conversationMap.set(partnerId, { lastMessage: msg, unreadCount: 0 });
      }
      if (!msg.read && msg.receiverId === userId) {
        conversationMap.get(partnerId).unreadCount++;
      }
    }

    const partnerIds = [...conversationMap.keys()];
    const partners = partnerIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, partnerIds))
      : [];
    const partnerMap = Object.fromEntries(partners.map(u => [u.id, u]));

    const conversations = partnerIds.map(pid => {
      const conv = conversationMap.get(pid);
      return {
        otherUser: partnerMap[pid] ? formatUser(partnerMap[pid]) : { id: pid, name: "Unknown", email: "", verified: false, reputationScore: 5, createdAt: new Date().toISOString() },
        lastMessage: formatMessage(conv.lastMessage),
        unreadCount: conv.unreadCount,
      };
    });

    return res.json(conversations);
  } catch (err) {
    logger.error({ err }, "GET /messages failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/messages/unread-count
router.get("/messages/unread-count", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const [row] = await db
      .select({ count: sql<number>`count(*)` })
      .from(messagesTable)
      .where(and(eq(messagesTable.receiverId, userId), eq(messagesTable.read, false)));
    return res.json({ count: Number(row?.count ?? 0) });
  } catch (err) {
    logger.error({ err }, "GET /messages/unread-count failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// POST /api/messages
router.post("/messages", requireAuth, async (req, res) => {
  try {
    const userId = getAuthUserId(req)!;
    const { receiverId, content } = req.body;

    if (!receiverId || !content?.trim()) {
      return res.status(400).json({ error: "receiverId and content are required" });
    }

    const [msg] = await db.insert(messagesTable).values({
      senderId: userId,
      receiverId,
      content: content.trim(),
      read: false,
    }).returning();

    // Create in-app notification for recipient
    const [sender] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);
    await db.insert(notificationsTable).values({
      userId: receiverId,
      type: "new_message",
      title: "New Message",
      body: `${sender?.name ?? "Someone"} sent you a message`,
      link: `/messages`,
    }).catch(() => {}); // don't fail if notification insert fails

    return res.status(201).json({ ...formatMessage(msg), sender: sender ? formatUser(sender) : undefined });
  } catch (err) {
    logger.error({ err }, "POST /messages failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /api/messages/:userId — conversation thread
router.get("/messages/:userId", requireAuth, async (req, res) => {
  try {
    const currentUserId = getAuthUserId(req)!;
    const otherUserId = req.params.userId;

    const messages = await db.select().from(messagesTable)
      .where(or(
        and(eq(messagesTable.senderId, currentUserId), eq(messagesTable.receiverId, otherUserId)),
        and(eq(messagesTable.senderId, otherUserId), eq(messagesTable.receiverId, currentUserId)),
      ))
      .orderBy(messagesTable.createdAt);

    // Mark received messages as read
    await db.update(messagesTable)
      .set({ read: true })
      .where(and(eq(messagesTable.senderId, otherUserId), eq(messagesTable.receiverId, currentUserId)));

    const userIds = [...new Set(messages.flatMap(m => [m.senderId, m.receiverId]))];
    const users = userIds.length
      ? await db.select().from(usersTable).where(inArray(usersTable.id, userIds))
      : [];
    const userMap = Object.fromEntries(users.map(u => [u.id, u]));

    return res.json(messages.map(m => ({
      ...formatMessage(m),
      sender: userMap[m.senderId] ? formatUser(userMap[m.senderId]) : undefined,
    })));
  } catch (err) {
    logger.error({ err }, "GET /messages/:userId failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

function formatMessage(m: any) {
  return {
    id: m.id,
    senderId: m.senderId,
    receiverId: m.receiverId,
    content: m.content,
    read: m.read,
    createdAt: m.createdAt?.toISOString?.() ?? m.createdAt,
  };
}

export default router;
