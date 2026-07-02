import { Server, Socket } from "socket.io";
import { createClerkClient } from "@clerk/express";
import { db, messagesTable, usersTable } from "@workspace/db";
import { eq, and, or } from "drizzle-orm";
import { logger } from "./lib/logger";

const onlineUsers = new Map<string, Set<string>>(); // userId → Set<socketId>

function getUserId(socket: Socket): string | null {
  return (socket.data.userId as string) ?? null;
}

function broadcastOnlineStatus(io: Server, userId: string, online: boolean) {
  io.emit("user:status", { userId, online });
}

export function setupSocketIO(io: Server) {
  // Auth middleware — verify Clerk session token
  io.use(async (socket, next) => {
    try {
      const token = socket.handshake.auth?.token as string | undefined;
      if (!token) return next(new Error("Unauthorized"));

      const clerk = createClerkClient({
        secretKey: process.env.CLERK_SECRET_KEY,
        publishableKey: process.env.CLERK_PUBLISHABLE_KEY,
      });

      const payload = await clerk.verifyToken(token);
      socket.data.userId = payload.sub;
      next();
    } catch (err) {
      logger.warn({ err }, "Socket auth failed");
      next(new Error("Unauthorized"));
    }
  });

  io.on("connection", (socket: Socket) => {
    const userId = getUserId(socket);
    if (!userId) return socket.disconnect();

    // Track online users
    if (!onlineUsers.has(userId)) onlineUsers.set(userId, new Set());
    onlineUsers.get(userId)!.add(socket.id);
    broadcastOnlineStatus(io, userId, true);
    logger.info({ userId, socketId: socket.id }, "Socket connected");

    // Tell this socket who is online
    socket.emit("online:list", Array.from(onlineUsers.keys()));

    // Join a DM room
    socket.on("join:dm", (peerId: string) => {
      const roomId = dmRoom(userId, peerId);
      socket.join(roomId);
    });

    // Typing indicators
    socket.on("typing:start", (peerId: string) => {
      const roomId = dmRoom(userId, peerId);
      socket.to(roomId).emit("typing:start", { userId });
    });

    socket.on("typing:stop", (peerId: string) => {
      const roomId = dmRoom(userId, peerId);
      socket.to(roomId).emit("typing:stop", { userId });
    });

    // Send message via socket
    socket.on("message:send", async (payload: { receiverId: string; content: string }, ack) => {
      try {
        const [msg] = await db.insert(messagesTable).values({
          senderId: userId,
          receiverId: payload.receiverId,
          content: payload.content,
        }).returning();

        const [sender] = await db.select().from(usersTable).where(eq(usersTable.id, userId)).limit(1);

        const formatted = {
          id: msg.id,
          senderId: msg.senderId,
          receiverId: msg.receiverId,
          content: msg.content,
          read: msg.read,
          createdAt: msg.createdAt?.toISOString?.() ?? msg.createdAt,
          sender: sender ? { id: sender.id, name: sender.name, avatarUrl: sender.avatarUrl } : undefined,
        };

        const roomId = dmRoom(userId, payload.receiverId);
        io.to(roomId).emit("message:new", formatted);
        ack?.({ ok: true, message: formatted });
      } catch (err) {
        logger.error({ err }, "Socket message:send failed");
        ack?.({ ok: false, error: "Failed to send message" });
      }
    });

    // Mark messages as read
    socket.on("message:read", async (senderId: string) => {
      await db.update(messagesTable)
        .set({ read: true })
        .where(and(
          eq(messagesTable.receiverId, userId),
          eq(messagesTable.senderId, senderId),
        )).catch(() => {});

      const roomId = dmRoom(userId, senderId);
      socket.to(roomId).emit("message:read", { readBy: userId, senderId });
    });

    socket.on("disconnect", () => {
      const sockets = onlineUsers.get(userId);
      if (sockets) {
        sockets.delete(socket.id);
        if (sockets.size === 0) {
          onlineUsers.delete(userId);
          broadcastOnlineStatus(io, userId, false);
        }
      }
      logger.info({ userId, socketId: socket.id }, "Socket disconnected");
    });
  });
}

function dmRoom(a: string, b: string) {
  return `dm:${[a, b].sort().join(":")}`;
}
