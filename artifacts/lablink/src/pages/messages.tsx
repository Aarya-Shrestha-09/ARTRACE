import { useState, useEffect, useRef, useCallback } from "react";
import { useUser, useAuth } from "@clerk/react";
import { io, Socket } from "socket.io-client";
import { useListConversations, useGetConversation, getListConversationsQueryKey, getGetConversationQueryKey } from "@workspace/api-client-react";
import { useQueryClient } from "@tanstack/react-query";

import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/hooks/use-toast";
import { Send, User, MessageCircle, Circle, CheckCheck, Paperclip } from "lucide-react";

const SOCKET_URL = import.meta.env.VITE_API_URL ?? window.location.origin.replace(/:\d+$/, ":8080");

interface Message {
  id: number;
  senderId: string;
  receiverId: string;
  content: string;
  read: boolean;
  createdAt: string;
}

export default function Messages() {
  const { user: clerkUser } = useUser();
  const { getToken } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [socket, setSocket] = useState<Socket | null>(null);
  const [liveMessages, setLiveMessages] = useState<Message[]>([]);
  const [typingUsers, setTypingUsers] = useState<Set<string>>(new Set());
  const [onlineUsers, setOnlineUsers] = useState<Set<string>>(new Set());
  const [socketReady, setSocketReady] = useState(false);
  const typingTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const isTypingRef = useRef(false);

  const { data: conversations, isLoading } = useListConversations();
  const { data: threadData, isLoading: threadLoading } = useGetConversation(
    selectedUserId ?? "",
    { query: { enabled: !!selectedUserId, queryKey: getGetConversationQueryKey(selectedUserId ?? "") } }
  );

  // Initialize Socket.io
  useEffect(() => {
    if (!clerkUser) return;

    let sock: Socket;

    async function connect() {
      const token = await getToken();
      if (!token) return;

      sock = io(SOCKET_URL, {
        auth: { token },
        transports: ["websocket", "polling"],
        reconnectionAttempts: 5,
      });

      sock.on("connect", () => setSocketReady(true));
      sock.on("disconnect", () => setSocketReady(false));

      sock.on("online:list", (userIds: string[]) => {
        setOnlineUsers(new Set(userIds));
      });

      sock.on("user:status", ({ userId, online }: { userId: string; online: boolean }) => {
        setOnlineUsers(prev => {
          const next = new Set(prev);
          if (online) next.add(userId); else next.delete(userId);
          return next;
        });
      });

      sock.on("message:new", (msg: Message) => {
        setLiveMessages(prev => {
          if (prev.find(m => m.id === msg.id)) return prev;
          return [...prev, msg];
        });
        qc.invalidateQueries({ queryKey: getListConversationsQueryKey() });
      });

      sock.on("typing:start", ({ userId }: { userId: string }) => {
        setTypingUsers(prev => new Set([...prev, userId]));
      });

      sock.on("typing:stop", ({ userId }: { userId: string }) => {
        setTypingUsers(prev => { const n = new Set(prev); n.delete(userId); return n; });
      });

      sock.on("message:read", ({ readBy }: { readBy: string }) => {
        setLiveMessages(prev => prev.map(m =>
          m.receiverId === readBy ? { ...m, read: true } : m
        ));
      });

      setSocket(sock);
    }

    connect();
    return () => { sock?.disconnect(); };
  }, [clerkUser]);

  // Join DM room when conversation changes
  useEffect(() => {
    if (!socket || !selectedUserId || !socketReady) return;
    socket.emit("join:dm", selectedUserId);
    setLiveMessages([]);
    setTypingUsers(new Set());
    // Mark messages read
    socket.emit("message:read", selectedUserId);
  }, [selectedUserId, socket, socketReady]);

  // Merge server thread + live messages
  const allMessages: Message[] = (() => {
    const base = (threadData as Message[] ?? []);
    const liveIds = new Set(base.map(m => m.id));
    const extras = liveMessages.filter(m => {
      if (liveIds.has(m.id)) return false;
      return (m.senderId === selectedUserId || m.receiverId === selectedUserId);
    });
    return [...base, ...extras];
  })();

  // Scroll to bottom
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [allMessages.length, typingUsers.size]);

  const handleTyping = useCallback(() => {
    if (!socket || !selectedUserId) return;
    if (!isTypingRef.current) {
      isTypingRef.current = true;
      socket.emit("typing:start", selectedUserId);
    }
    if (typingTimeout.current) clearTimeout(typingTimeout.current);
    typingTimeout.current = setTimeout(() => {
      isTypingRef.current = false;
      socket.emit("typing:stop", selectedUserId);
    }, 1500);
  }, [socket, selectedUserId]);

  async function handleSend() {
    if (!message.trim() || !selectedUserId || !socket) return;
    setSending(true);
    const content = message.trim();
    setMessage("");
    if (isTypingRef.current) {
      isTypingRef.current = false;
      socket.emit("typing:stop", selectedUserId);
    }
    try {
      await new Promise<void>((resolve, reject) => {
        socket.emit("message:send", { receiverId: selectedUserId, content }, (res: any) => {
          if (res?.ok) resolve(); else reject(new Error(res?.error ?? "Failed"));
        });
      });
      qc.invalidateQueries({ queryKey: getListConversationsQueryKey() });
    } catch {
      toast({ title: "Error", description: "Could not send message.", variant: "destructive" });
    } finally {
      setSending(false);
    }
  }

  const selectedConv = conversations?.find(c => c.otherUser.id === selectedUserId);
  const peerOnline = selectedUserId ? onlineUsers.has(selectedUserId) : false;
  const peerTyping = selectedUserId ? typingUsers.has(selectedUserId) : false;

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-5xl">
        <h1 className="text-2xl font-bold mb-6">Messages</h1>
        <div className="bg-card border rounded-2xl overflow-hidden flex h-[620px] shadow-sm">
          {/* Sidebar */}
          <div className="w-72 border-r flex flex-col shrink-0">
            <div className="p-4 border-b flex items-center justify-between">
              <h2 className="font-semibold text-sm text-muted-foreground uppercase tracking-wide">Conversations</h2>
              {socketReady && (
                <div className="flex items-center gap-1 text-xs text-green-600">
                  <Circle className="h-2 w-2 fill-current" />
                  Live
                </div>
              )}
            </div>
            <div className="flex-1 overflow-y-auto">
              {isLoading ? (
                <div className="p-4 space-y-3">
                  {[1,2,3].map(i => <Skeleton key={i} className="h-14" />)}
                </div>
              ) : conversations?.length === 0 ? (
                <div className="p-6 text-center text-muted-foreground text-sm">
                  <MessageCircle className="h-8 w-8 mx-auto mb-2 opacity-30" />
                  No conversations yet
                </div>
              ) : (
                conversations?.map(conv => {
                  const isOnline = onlineUsers.has(conv.otherUser.id);
                  return (
                    <button
                      key={conv.otherUser.id}
                      onClick={() => setSelectedUserId(conv.otherUser.id)}
                      className={`w-full p-4 flex items-center gap-3 text-left hover:bg-muted transition-colors ${selectedUserId === conv.otherUser.id ? "bg-muted" : ""}`}
                    >
                      <div className="relative h-10 w-10 shrink-0">
                        <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center">
                          {conv.otherUser.avatarUrl ? (
                            <img src={conv.otherUser.avatarUrl} alt={conv.otherUser.name} className="h-full w-full rounded-full object-cover" />
                          ) : (
                            <User className="h-5 w-5 text-primary" />
                          )}
                        </div>
                        <span className={`absolute bottom-0 right-0 h-3 w-3 rounded-full border-2 border-card ${isOnline ? "bg-green-500" : "bg-gray-300"}`} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm truncate">{conv.otherUser.name}</div>
                        <div className="text-xs text-muted-foreground truncate">{conv.lastMessage.content}</div>
                      </div>
                      {conv.unreadCount > 0 && (
                        <Badge className="h-5 w-5 flex items-center justify-center p-0 text-xs shrink-0">
                          {conv.unreadCount}
                        </Badge>
                      )}
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Thread */}
          <div className="flex-1 flex flex-col min-w-0">
            {!selectedUserId ? (
              <div className="flex-1 flex items-center justify-center text-muted-foreground">
                <div className="text-center">
                  <MessageCircle className="h-12 w-12 mx-auto mb-3 opacity-20" />
                  <p className="font-medium">Select a conversation</p>
                  <p className="text-sm text-muted-foreground mt-1">Messages are end-to-end secured</p>
                </div>
              </div>
            ) : (
              <>
                {/* Header */}
                <div className="p-4 border-b flex items-center gap-3 bg-card">
                  <div className="relative h-9 w-9 shrink-0">
                    <div className="h-9 w-9 rounded-full bg-primary/10 flex items-center justify-center">
                      <User className="h-4 w-4 text-primary" />
                    </div>
                    <span className={`absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-card ${peerOnline ? "bg-green-500" : "bg-gray-300"}`} />
                  </div>
                  <div>
                    <div className="font-semibold text-sm">{selectedConv?.otherUser.name ?? "User"}</div>
                    <div className="text-xs text-muted-foreground">
                      {peerTyping ? (
                        <span className="text-primary animate-pulse">typing…</span>
                      ) : peerOnline ? (
                        "Active now"
                      ) : (
                        "Offline"
                      )}
                    </div>
                  </div>
                </div>

                {/* Messages */}
                <div className="flex-1 overflow-y-auto p-4 space-y-3">
                  {threadLoading ? (
                    <div className="space-y-3">
                      {[1,2,3].map(i => <Skeleton key={i} className="h-10 w-64" />)}
                    </div>
                  ) : (
                    allMessages.map((msg, i) => {
                      const isMe = msg.senderId === clerkUser?.id;
                      const showTime = i === 0 || new Date(msg.createdAt).getTime() - new Date(allMessages[i-1].createdAt).getTime() > 5 * 60 * 1000;
                      return (
                        <div key={msg.id}>
                          {showTime && (
                            <div className="text-center text-xs text-muted-foreground my-2">
                              {new Date(msg.createdAt).toLocaleString([], { hour: "2-digit", minute: "2-digit", month: "short", day: "numeric" })}
                            </div>
                          )}
                          <div className={`flex ${isMe ? "justify-end" : "justify-start"}`}>
                            <div className={`max-w-[70%] rounded-2xl px-4 py-2.5 text-sm ${
                              isMe ? "bg-primary text-primary-foreground rounded-br-sm" : "bg-muted rounded-bl-sm"
                            }`}>
                              {msg.content}
                              <div className={`flex items-center gap-1 justify-end mt-0.5 ${isMe ? "text-primary-foreground/60" : "text-muted-foreground"}`}>
                                <span className="text-xs">
                                  {new Date(msg.createdAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                                </span>
                                {isMe && msg.read && <CheckCheck className="h-3 w-3" />}
                              </div>
                            </div>
                          </div>
                        </div>
                      );
                    })
                  )}

                  {/* Typing indicator */}
                  {peerTyping && (
                    <div className="flex justify-start">
                      <div className="bg-muted rounded-2xl rounded-bl-sm px-4 py-3 flex gap-1 items-center">
                        {[0,1,2].map(i => (
                          <span
                            key={i}
                            className="h-2 w-2 bg-muted-foreground rounded-full animate-bounce"
                            style={{ animationDelay: `${i * 150}ms` }}
                          />
                        ))}
                      </div>
                    </div>
                  )}
                  <div ref={bottomRef} />
                </div>

                {/* Input */}
                <div className="p-4 border-t bg-card flex gap-2 items-center">
                  <Input
                    value={message}
                    onChange={e => { setMessage(e.target.value); handleTyping(); }}
                    placeholder="Type a message…"
                    onKeyDown={e => e.key === "Enter" && !e.shiftKey && handleSend()}
                    className="rounded-full"
                  />
                  <Button
                    onClick={handleSend}
                    disabled={sending || !message.trim() || !socketReady}
                    size="icon"
                    className="rounded-full shrink-0"
                  >
                    <Send className="h-4 w-4" />
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
