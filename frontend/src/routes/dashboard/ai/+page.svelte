<script context="module">
	// where the reader left each conversation (distance from the bottom) and which one was open, kept while the app is open
	const scrollMemory = new Map();
	let lastActiveConversation = null;
</script>

<script>
	import { t, currentLang } from '$lib/i18nStore';
	import { isTouchKeyboard, fitPane } from '$lib/mobileViewport';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { onMount, onDestroy, tick } from 'svelte';
	import Modal from '$lib/components/Modal.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import AlanbixFace from '$lib/components/AlanbixFace.svelte';
	import { marked } from 'marked';
	import { wsMessageStore } from '$lib/ws';
	import { API_URL } from '$lib/config';
	import { aiUnreadCount } from '$lib/pmStore';

	// Configure marked for safe rendering
	marked.setOptions({ breaks: true, gfm: true });

	function parseMd(text) {
		if (!text) return '';
		return marked.parse(text);
	}
	/**
	 * Format a message timestamp for display.
	 * - Today: HH:MM
	 * - Within 7 days: Weekday HH:MM
	 * - Older: DD/MM HH:MM
	 */
	function formatMsgTime(ts) {
		if (!ts) return '';
		const d = new Date(ts.endsWith('Z') ? ts : ts + 'Z');
		if (isNaN(d)) return '';
		const now = new Date();
		const diffDays = Math.floor((now - d) / 86400000);
		const hh = d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
		if (diffDays === 0) return hh;
		if (diffDays < 7) return d.toLocaleDateString('fr-FR', { weekday: 'short' }) + ' ' + hh;
		return d.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' }) + ' ' + hh;
	}
	function escapeHtml(text) {
		if (!text) return '';
		return text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
	}
	function estimateTokens(text) {
		if (!text) return 0;
		return Math.ceil(text.length / 3.5);
	}

	let conversations = [];
	let showMobileHistory = false;
	let currentUserMsgId = null;
	let pollInterval = null;
	let activeChatPingInterval = null;
	let activeId = null;
	let messages = [];
	let usage = { estimated_tokens: 0 };
	let compression = { mode: null, auto_mode: null, compressed_at: null, context: null };
	let userObj = null;
	let iaConfig = { context_window: 4096 };
	let query = '';
	let loading = false;
	let autoScrollEnabled = true;
	let isAutoScrolling = false;
	let textareaRef;
	let lastReadMessageId = null;
	let firstUnreadIdx = -1;
	let showScrollToBottom = false;
	let innerWidth = typeof window !== 'undefined' ? window.innerWidth : 1200;
	$: isMobile = innerWidth <= 900;



	// Call Admin modal
	let showCallAdminModal = false;
	let callAdminReason = '';
	let callAdminLoading = false;

	function getCallAdminErrorText(errCode, params) {
		if (errCode === 'disabled') return $t('ai_call_admin_err_disabled');
		if (errCode === 'cooldown') return $t('ai_call_admin_err_cooldown', { minutes_left: params?.minutes_left || 0 });
		if (errCode === 'daily_limit') return $t('ai_call_admin_err_daily_limit', { limit: params?.limit || 0 });
		if (errCode === 'global_limit') return $t('ai_call_admin_err_global_limit');
		return $t('ai_call_admin_toast_cooldown');
	}

	async function callAdmin() {
		if (!callAdminReason.trim()) return;
		callAdminLoading = true;
		try {
			const res = await api.post('/ia/call-admin', {
				reason: callAdminReason,
				question: callAdminReason,
				conversation_id: activeId
			});
			showCallAdminModal = false;
			callAdminReason = '';
			// Toast inline in the conversation
			messages = [...messages, { role: 'system', content: $t('ai_call_admin_toast_ok'), timestamp: new Date().toISOString() }];
		} catch(err) {
			modalTitle = $t('error');
			// If backend returned a JSON body with err_code
			let msg = err.message || $t('ai_call_admin_toast_cooldown');
			if (err.error_code) {
				msg = getCallAdminErrorText(err.error_code, err.params);
			}
			modalMessage = msg;
			modalType = 'error';
			modalConfirmCallback = null;
			showModal = true;
		} finally {
			callAdminLoading = false;
		}
	}

	async function checkAndOpenCallAdmin() {
		try {
			const check = await api.get('/ia/call-admin/check-cooldown');
			if (check.allowed) {
				showCallAdminModal = true;
			} else {
				modalTitle = $t('error');
				modalMessage = getCallAdminErrorText(check.error_code, check.params);
				modalType = 'error';
				modalConfirmCallback = null;
				showModal = true;
			}
		} catch(err) {
			console.error('checkCallAdmin error', err);
			modalTitle = $t('error');
			modalMessage = err.message || $t('ai_availability_error');
			modalType = 'error';
			modalConfirmCallback = null;
			showModal = true;
		}
	}

	// When the area above the input shrinks (on-screen keyboard) or grows back, keep the messages at the same
	// distance from the input. The distance is remembered while the reader scrolls; the browser clamps the
	// position by itself when the area grows, so it cannot be re-read then.
	let sizeObserver = null;
	let observedEl = null;
	let lastClientH = 0;
	let distFromBottom = 0;
	let lastResizeAt = 0;
	let userMoved = false;
	function watchScrollSize(el) {
		if (el === observedEl) return;
		sizeObserver?.disconnect();
		observedEl = el;
		if (!el || typeof ResizeObserver === 'undefined') return;
		lastClientH = el.clientHeight;
		sizeObserver = new ResizeObserver(() => {
			const h = el.clientHeight;
			if (h === lastClientH) return;
			lastClientH = h;
			lastResizeAt = performance.now();
			el.scrollTop = Math.max(0, el.scrollHeight - h - distFromBottom);
		});
		sizeObserver.observe(el);
	}
	$: watchScrollSize(chatContainer);

	// Reopening a conversation puts it back where it was left; false when it was read to the end
	function restoreScroll(id) {
		const dist = scrollMemory.get(id) ?? 0;
		if (!chatContainer || dist <= 0) return false;
		userMoved = false;
		const apply = () => {
			if (!chatContainer || userMoved || activeId !== id) return;
			distFromBottom = dist;
			lastResizeAt = performance.now();
			chatContainer.scrollTop = Math.max(0, chatContainer.scrollHeight - chatContainer.clientHeight - dist);
		};
		apply();
		requestAnimationFrame(apply);
		setTimeout(apply, 150);
		setTimeout(apply, 450);
		return true;
	}

	function handleScroll() {
		if (chatContainer && activeId && performance.now() - lastResizeAt > 200) {
			distFromBottom = Math.max(0, Math.round(chatContainer.scrollHeight - chatContainer.scrollTop - chatContainer.clientHeight));
			scrollMemory.set(activeId, distFromBottom);
		}
		if (isAutoScrolling || !chatContainer) return;
		const threshold = 50;
		const isAtBottom = chatContainer.scrollHeight - chatContainer.scrollTop - chatContainer.clientHeight < threshold;
		autoScrollEnabled = isAtBottom;
		showScrollToBottom = chatContainer.scrollTop + chatContainer.clientHeight < chatContainer.scrollHeight - 300;
	}


	// Live token counting — only count messages that Ollama will actually receive
	$: toolsEnabled = iaConfig.tool_calling_mode !== 'disabled';
	$: systemPromptTokens = iaConfig.system_prompt ? Math.ceil(iaConfig.system_prompt.length / 3.5) : 800;
	// 500 tokens buffer for user profile details, Ollama wrapping tags, and potential RAG database search context chunks
	$: systemOverhead = systemPromptTokens + 500 + (toolsEnabled ? 3000 : 0);

	$: liveTokens = (() => {
		let activeMessages = compression.compressed_at
			? messages.filter(m => {
				if (!m.timestamp) return true;
				return new Date(m.timestamp).getTime() >= new Date(compression.compressed_at).getTime();
			})
			: messages;
		let total = activeMessages.reduce((sum, m) => sum + (m.content ? m.content.length : 0), 0);
		if (compression.context) total += compression.context.length;
		total += query.length;
		return Math.ceil(total / 3.5) + systemOverhead;
	})();
	$: contextWindow = (() => {
		const cfgVal = iaConfig.context_window || 4096;
		return toolsEnabled ? Math.max(8192, cfgVal) : cfgVal;
	})();
	$: usedTokens = Math.max(0, liveTokens - systemOverhead);
	$: availableTokens = Math.max(0, contextWindow - systemOverhead);
	$: tokenPct = (() => {
		if (availableTokens <= 0) return 0;
		return Math.min(100, Math.round((usedTokens / availableTokens) * 100));
	})();

	$: compressionInsertIdx = (() => {
		if (!compression.compressed_at || !compression.mode) return -1;
		const compTime = new Date(compression.compressed_at).getTime();
		const idx = messages.findIndex(m => {
			const mTime = m.timestamp ? new Date(m.timestamp).getTime() : Date.now();
			return mTime >= compTime;
		});
		return idx >= 0 ? idx : messages.length; // if no messages after, insert at end
	})();



	// Admin notification
	let adminNotification = null;
	let unsub = null;
	let isMounted = true;

	function dismissNotification() { adminNotification = null; }
	function goToNotifiedConv() {
		if (adminNotification) {
			selectConversation(adminNotification.conversation_id, true);
			adminNotification = null;
		}
	}
	// Rename modal
	let showRenameModal = false;
	let renamingConvId = null;
	let renameTitle = '';
	let renameSuggesting = false;

	async function openRename(conv) {
		renamingConvId = conv.id;
		renameTitle = conv.title;
		showRenameModal = true;
	}
	async function saveRename() {
		if (!renamingConvId || !renameTitle.trim()) return;
		try {
			await api.patch(`/ia/conversations/${renamingConvId}/title`, { title: renameTitle.trim() });
			const conv = conversations.find(c => c.id === renamingConvId);
			if (conv) { conv.title = renameTitle.trim(); conversations = conversations; }
			showRenameModal = false;
		} catch(e) { askConfirm($t('error'), e.message, 'error', null); }
	}
	async function suggestTitle() {
		if (!renamingConvId) return;
		renameSuggesting = true;
		try {
			// Fire-and-forget: returns {status:"pending"} immediately
			// Result arrives via WebSocket (title_suggestion_ready)
			await api.post(`/ia/conversations/${renamingConvId}/suggest-title`, {});
			// Keep spinner — WebSocket will clear it when result arrives
		} catch(e) {
			renameSuggesting = false;
			askConfirm($t('error'), e.message, 'error', null);
		}
	}
	let showCompressionModal = false;
	let compressionReason = ''; // 'manual' or 'auto'
	let pendingQuery = ''; // message deferred until after compression
	let pendingImagePath = null;
	let editingMsgId = null;
	let editingMsgContent = '';
	let editingContext = false;
	let editContextText = '';
	let chatContainer = null;
	let adminOverride = false;
	let iaBlocked = false;
	let autoCompressNotif = false;
	let compressing = false;

	// Queue state (G-52)
	let queuePosition = 0;
	let queueEstWait = 0;
	let queueEntryId = null;
	let queued = false;
	let busyOtherConv = false; // true when user has active request in ANOTHER conversation

	// Generation progress bar metrics
	let avgDuration = 15;
	let elapsedTime = 0;
	let progressInterval = null;
	let lastLoading = false;

	$: if (loading && !lastLoading) {
		elapsedTime = 0;
		lastLoading = true;
	} else if (!loading) {
		if (lastLoading) {
			tick().then(() => {
				if (textareaRef) textareaRef.focus();
			});
		}
		lastLoading = false;
	}

	$: if (activeId) {
		tick().then(() => {
			if (textareaRef) textareaRef.focus();
		});
	}

	$: currentStatus = messages[messages.length - 1]?.role === 'bot' ? messages[messages.length - 1]?.status : null;
	$: if (loading && !queued && !compressing && currentStatus !== 'done' && currentStatus !== 'generating') {
		if (currentStatus === 'tool_call') {
			if (progressInterval) {
				clearInterval(progressInterval);
				progressInterval = null;
			}
		} else {
			if (!progressInterval) {
				progressInterval = setInterval(() => {
					elapsedTime += 0.1;
				}, 100);
			}
		}
	} else {
		if (progressInterval) {
			clearInterval(progressInterval);
			progressInterval = null;
		}
	}

	// Rotating typing messages (Astérix/Alanbix themed)
	const typingMessagesKeys = [
		'ai_typing_1',
		'ai_typing_2',
		'ai_typing_3',
		'ai_typing_4',
		'ai_typing_5',
		'ai_typing_6',
		'ai_typing_7',
		'ai_typing_8',
		'ai_typing_9',
		'ai_typing_10',
		'ai_typing_11',
		'ai_typing_12',
		'ai_typing_13',
		'ai_typing_14'
	];
	let typingMsgIdx = 0;
	let typingFade = true;
	let typingInterval = null;
	$: typingText = $t(typingMessagesKeys[typingMsgIdx]);
	$: if (loading && !compressing && !queued) {
		if (!typingInterval) {
			typingMsgIdx = Math.floor(Math.random() * typingMessagesKeys.length);
			typingInterval = setInterval(() => {
				typingFade = false;
				setTimeout(() => {
					typingMsgIdx = (typingMsgIdx + 1) % typingMessagesKeys.length;
					typingFade = true;
				}, 200);
			}, 5000);
		}
	} else {
		if (typingInterval) { clearInterval(typingInterval); typingInterval = null; }
	}

	// Image attachment
	let pendingImage = null;      // File object
	let pendingImagePreview = ''; // data URL for preview
	let fileInput = null;         // hidden file input ref

	function handlePaste(e) {
		const items = e.clipboardData?.items;
		if (!items) return;
		for (const item of items) {
			if (item.type.startsWith('image/')) {
				e.preventDefault();
				const file = item.getAsFile();
				attachImage(file);
				break;
			}
		}
	}

	function handleFileSelect(e) {
		const file = e.target.files?.[0];
		if (file) attachImage(file);
		if (fileInput) fileInput.value = '';
	}

	function attachImage(file) {
		if (file.size > 8 * 1024 * 1024) { askConfirm($t('error'), $t('profile_avatar_too_large'), 'error', null); return; }
		pendingImage = file;
		const reader = new FileReader();
		reader.onload = (e) => { pendingImagePreview = e.target.result; };
		reader.readAsDataURL(file);
	}

	function clearPendingImage() { pendingImage = null; pendingImagePreview = ''; }


	async function scrollToBottom() {
		if (!autoScrollEnabled) return;
		await tick();
		if (chatContainer) {
			isAutoScrolling = true;
			chatContainer.scrollTop = chatContainer.scrollHeight;
			distFromBottom = 0;
			setTimeout(() => {
				isAutoScrolling = false;
			}, 50);
		}
	}

	let showModal = false;
	let modalTitle = '';
	let modalMessage = '';
	let modalType = 'info';
	let modalConfirmCallback = null;

	function askConfirm(title, message, type, callback) {
		modalTitle = title;
		modalMessage = message;
		modalType = type;
		modalConfirmCallback = callback;
		showModal = true;
	}

	onMount(async () => {
		isMounted = true;
		aiUnreadCount.set(0);
		await loadConversations();
		if (!isMounted) return;
		iaConfig = await api.get('/ia/config');
		if (!isMounted) return;
		try { userObj = await api.get('/me'); iaBlocked = !!userObj.ia_blocked; } catch(e) {}
		if (!isMounted) return;
		try {
			const qs = await api.get('/ia/queue/status');
			if (qs && qs.avg_duration !== undefined) {
				avgDuration = qs.avg_duration;
			}
		} catch {}
		if (!isMounted) return;

		// Periodically ping backend to indicate we are actively viewing the activeId conversation
		activeChatPingInterval = setInterval(async () => {
			if (activeId) {
				try { await api.post(`/ia/active-chat/${activeId}`, {}); } catch(e) {}
			}
		}, 4000);

		// Listen for admin intervention and chat updates via WebSocket
		unsub = wsMessageStore.subscribe(msg => {
			if (msg && msg.user_id !== undefined) {
				// Only process messages targeting this user (unless it's an admin listening, but here we are on the player page)
				if (!userObj || msg.user_id !== userObj.id) return;
				
				if (msg.type === 'admin_override_updated') {
					if (activeId === msg.conversation_id) {
						adminOverride = msg.admin_override;
					}
				}
				
				if (msg.type === 'admin_message') {
					// If the user is viewing this conversation, refresh messages live and mark read
					if (activeId === msg.conversation_id) {
						selectConversation(activeId);
					} else {
						// Otherwise, mark conversation as having unread messages
						const conv = conversations.find(c => c.id === msg.conversation_id);
						if (conv) {
							conv.has_new_messages = true;
							conv.unread_count = (conv.unread_count || 0) + 1;
							conversations = conversations;
						}
					}
					// Show notification
					adminNotification = msg;
					// Auto-dismiss after 10s
					setTimeout(() => { if (adminNotification && adminNotification.message_id === msg.message_id) adminNotification = null; }, 10000);
				}
				if (msg && msg.type === 'ia_message_deleted') {
					if (activeId === msg.conversation_id && !isProcessingLocalAction) {
						selectConversation(activeId);
					}
				}
				if (msg && msg.type === 'chat_updated' && msg.role === 'bot') {
					// Bot/AI finished writing or responded
					if (activeId === msg.conversation_id) {
						selectConversation(activeId);
					} else {
						const conv = conversations.find(c => c.id === msg.conversation_id);
						if (conv) {
							conv.has_new_messages = true;
							conv.unread_count = (conv.unread_count || 0) + 1;
							conversations = conversations;
						}
					}
				}
				if (msg && msg.type === 'conv_title_updated') {
					const conv = conversations.find(c => c.id === msg.conversation_id);
					if (conv) {
						conv.title = msg.title;
						conversations = conversations;
					}
				}
			}
			// AI title suggestion result (fire-and-forget → WebSocket push)
			if (msg && msg.type === 'title_suggestion_ready' && msg.user_id === userObj?.id) {
				renameSuggesting = false;
				if (showRenameModal && renamingConvId === msg.conversation_id) {
					if (msg.suggestion) {
						renameTitle = msg.suggestion;
					} else if (msg.error) {
						askConfirm($t('error'), msg.error, 'error', null);
					}
				}
			}
		});
	});

	onDestroy(() => {
		isMounted = false;
		sizeObserver?.disconnect();
		if (unsub) unsub();
		if (progressInterval) clearInterval(progressInterval);
		if (activeChatPingInterval) clearInterval(activeChatPingInterval);
		if (typingInterval) clearInterval(typingInterval);
		if (pollInterval) clearInterval(pollInterval);
	});

	async function loadConversations() {
		conversations = await api.get('/ia/conversations');
		if (conversations.length > 0 && !activeId) {
			// back on the page: reopen the conversation that was open
			const remembered = conversations.find(c => c.id === lastActiveConversation);
			selectConversation((remembered || conversations[0]).id);
		}
	}

	async function selectConversation(id, forceScroll = false) {
		const isNew = id !== activeId;
		activeId = id;
		lastActiveConversation = id;
		// Send immediate ping on active conversation change
		try { api.post(`/ia/active-chat/${id}`, {}); } catch(e) {}
		const res = await api.get(`/ia/conversations/${id}/messages`);
		lastReadMessageId = res.last_read_message_id || 0;
		messages = res.messages;
		if (isNew) {
			firstUnreadIdx = (lastReadMessageId && messages.length) ? messages.findIndex((m, i) => i > 0 && m.id > lastReadMessageId && m.role !== 'user') : -1;
		}
		usage = res.usage || { estimated_tokens: 0 };
		compression = res.compression || { mode: null };
		adminOverride = res.admin_override || false;
		if (isNew || forceScroll) {
			autoScrollEnabled = true;
		}
		await tick();
		if (isNew && !forceScroll && restoreScroll(id)) {
			autoScrollEnabled = false;
		} else {
			scrollToBottom();
		}

		// Check if user has an active/queued AI request FOR THIS conversation
		busyOtherConv = false;
		try {
			const qs = await api.get('/ia/queue/status');
			if (qs && qs.avg_duration !== undefined) {
				avgDuration = qs.avg_duration;
			}
			if (qs && (qs.status === 'processing' || qs.status === 'queued')) {
				if (qs.conversation_id === id) {
					loading = true;
					queued = qs.status === 'queued';
					queuePosition = qs.position || 0;
					queueEstWait = qs.estimated_wait || 0;
					queueEntryId = qs.entry_id || null;
					
					// Start progress time calculation if active/processing
					if (qs.status === 'processing' && !progressInterval) {
						elapsedTime = 0;
						progressInterval = setInterval(() => {
							elapsedTime += 0.1;
						}, 100);
					}

					// Start ASTÉRIX typing indicator message cycle if loading
					if (!typingInterval) {
						typingMsgIdx = Math.floor(Math.random() * typingMessagesKeys.length);
						typingInterval = setInterval(() => {
							typingFade = false;
							setTimeout(() => {
								typingMsgIdx = (typingMsgIdx + 1) % typingMessagesKeys.length;
								typingFade = true;
							}, 200);
						}, 5000);
					}

					// Add a placeholder bot message to show the typing indicator
					const lastMsg = messages[messages.length - 1];
					if (!lastMsg || lastMsg.role !== 'bot' || lastMsg.content !== '') {
						messages = [...messages, { id: Date.now(), role: 'bot', content: '' }];
					}
					scrollToBottom();
					// Record initial DB message count for change detection
					const initialCount = res.messages.length;
					// Poll for completion: check if bot message appeared in DB
					if (pollInterval) clearInterval(pollInterval);
					pollInterval = setInterval(async () => {
						if (activeId !== id) { clearInterval(pollInterval); pollInterval = null; return; }
						try {
							const fresh = await api.get(`/ia/conversations/${id}/messages`);
							const qsNow = await api.get('/ia/queue/status');
							if (qsNow && qsNow.avg_duration !== undefined) {
								avgDuration = qsNow.avg_duration;
							}
							if (qsNow && qsNow.status === 'queued') {
								queuePosition = qsNow.position || 0;
								queueEstWait = qsNow.estimated_wait || 0;
							} else if (qsNow && qsNow.status === 'processing') {
								queued = false; queuePosition = 0;
								// Start timer if transitioned from queued to processing
								if (!progressInterval) {
									elapsedTime = 0;
									progressInterval = setInterval(() => {
										elapsedTime += 0.1;
									}, 100);
								}
							}
							if (fresh.messages.length > initialCount || !qsNow || !qsNow.status) {
								clearInterval(pollInterval);
								pollInterval = null;
								if (progressInterval) { clearInterval(progressInterval); progressInterval = null; }
								if (typingInterval) { clearInterval(typingInterval); typingInterval = null; }
								messages = fresh.messages;
								usage = fresh.usage || { estimated_tokens: 0 };
								loading = false;
								queued = false; queuePosition = 0; queueEntryId = null;
								scrollToBottom();
							}
						} catch { 
							clearInterval(pollInterval); 
							pollInterval = null;
							if (progressInterval) { clearInterval(progressInterval); progressInterval = null; }
							if (typingInterval) { clearInterval(typingInterval); typingInterval = null; }
							loading = false; 
						}
					}, 2000);
				} else {
					// Request is for a DIFFERENT conversation — block input here
					busyOtherConv = true;
					queueEntryId = qs.entry_id || null;
				}
			}
		} catch {}
	}

	async function newConversation() {
		const res = await api.post('/ia/conversations', { 
			title: get(t)('ai_default_chat_title'),
			model: iaConfig.model
		});
		await loadConversations();
		await selectConversation(res.id);
	}

	async function deleteConversation(id) {
		askConfirm($t('ai_confirm_delete_title'), $t('ai_confirm_delete_desc'), 'error', async () => {
			await api.delete(`/ia/conversations/${id}`);
			if (activeId === id) activeId = null;
			await loadConversations();
		});
	}

	async function applyCompression(mode) {
		showCompressionModal = false;
		compressing = true;
		loading = true;
		try {
			await api.post(`/ia/compress/${activeId}`, { mode, lang: $currentLang });
			compressing = false;
			await selectConversation(activeId);
			// Scroll to the compression block so the user sees it immediately
			await tick();
			const ctxEl = chatContainer?.querySelector('.context-block');
			if (ctxEl) {
				isAutoScrolling = true;
				ctxEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
				setTimeout(() => { isAutoScrolling = false; }, 500);
			}
			autoCompressNotif = true;
			setTimeout(() => { autoCompressNotif = false; }, 5000);
			// If there was a pending message deferred by the context check, send it now
			if (pendingQuery) {
				// Pause so the user can see the compression result before the AI responds
				await new Promise(r => setTimeout(r, 1800));
				query = pendingQuery;
				pendingQuery = '';
				pendingImagePath = null;
				loading = false;
				await send(false, true);
				return;
			}
		} catch (e) {
			compressing = false;
			askConfirm($t('error'), e.message, 'error', null);
			// Restore pending query so user doesn't lose their message
			if (pendingQuery) { query = pendingQuery; pendingQuery = ''; }
		}
		loading = false;
	}

	async function revertCompression() {
		askConfirm($t('ai_confirm_revert_title'), $t('ai_confirm_revert_desc'), 'warning', async () => {
			await api.delete(`/ia/compress/${activeId}`);
			await selectConversation(activeId);
		});
	}

	let isProcessingLocalAction = false;

	async function deleteMsg(id) {
		askConfirm($t('ai_confirm_delete_msg_title'), $t('ai_confirm_delete_msg_desc'), 'error', async () => {
			isProcessingLocalAction = true;
			try {
				const idx = messages.findIndex(m => m.id === id);
				if (idx === -1) return;
				const toDelete = messages.slice(idx);
				for (const m of toDelete) {
					await api.delete(`/ia/message/${m.id}`);
				}
				
				// If all messages after compression are deleted, automatically revert the compression
				const remainingAfterDelete = messages.slice(0, idx).filter(m => {
					if (m.role !== 'user' && m.role !== 'bot') return false;
					if (!compression.compressed_at) return true;
					const mTime = m.timestamp ? new Date(m.timestamp).getTime() : Date.now();
					return mTime >= new Date(compression.compressed_at).getTime();
				});
				if (remainingAfterDelete.length === 0 && compression.mode) {
					await api.delete(`/ia/compress/${activeId}`);
				}
				
				await selectConversation(activeId);
			} finally {
				isProcessingLocalAction = false;
			}
		});
	}

	async function regenerate() {
		try {
			const res = await api.post(`/ia/regenerate/${activeId}`, {});
			query = res.last_user_content;
			await selectConversation(activeId);
			await send(true);
		} catch (e) {
			askConfirm($t('error'), e.message, 'error', null);
			loading = false;
		}
	}

	async function editMsg(msg) {
		editingMsgId = msg.id;
		editingMsgContent = msg.content;
	}

	async function saveEdit(msg) {
		if (!editingMsgId) return;
		if (editingMsgContent !== msg.content) {
			await editAndResend();
		} else {
			await api.put(`/ia/message/${editingMsgId}`, { content: editingMsgContent });
			editingMsgId = null;
			await selectConversation(activeId);
		}
	}

	async function cancelEdit() {
		editingMsgId = null;
		editingMsgContent = '';
	}

	async function retryFromMsg(msg) {
		isProcessingLocalAction = true;
		try {
			// Delete all messages after this user message, then re-send
			const idx = messages.findIndex(m => m.id === msg.id);
			const toDelete = messages.slice(idx + 1);
			for (const m of toDelete) {
				await api.delete(`/ia/message/${m.id}`);
			}
			query = msg.content;
			// Delete the original user message too (send() will re-create it)
			await api.delete(`/ia/message/${msg.id}`);
			await selectConversation(activeId);
			await send();
		} finally {
			isProcessingLocalAction = false;
		}
	}

	async function editAndResend(msg) {
		isProcessingLocalAction = true;
		try {
			// Save the edit, then retry from this message
			await api.put(`/ia/message/${editingMsgId}`, { content: editingMsgContent });
			const idx = messages.findIndex(m => m.id === editingMsgId);
			const toDelete = messages.slice(idx + 1);
			for (const m of toDelete) {
				await api.delete(`/ia/message/${m.id}`);
			}
			query = editingMsgContent;
			await api.delete(`/ia/message/${editingMsgId}`);
			editingMsgId = null;
			await selectConversation(activeId);
			await send();
		} finally {
			isProcessingLocalAction = false;
		}
	}

	function autoResize(node) {
		const resize = () => {
			node.style.height = 'auto';
			node.style.height = (node.scrollHeight + 4) + 'px';
		};
		setTimeout(resize, 0);
		node.addEventListener('input', resize);
		return {
			destroy() {
				node.removeEventListener('input', resize);
			}
		};
	}

	function startEditContext() {
		editContextText = compression.context || '';
		editingContext = true;
	}

	async function saveContextEdit() {
		await api.put(`/ia/compress/${activeId}/edit`, { context: editContextText });
		editingContext = false;
		await selectConversation(activeId);
	}

	async function cancelQueue() {
		try {
			if (queueEntryId) {
				await api.delete(`/ia/queue/${queueEntryId}`);
			} else {
				await api.delete('/ia/queue/user/cancel');
			}
		} catch {}
		queued = false;
		queuePosition = 0;
		queueEntryId = null;
		loading = false;
	}

	async function runClientTool(name, args, callId) {
		let result = {};
		const host = args.host || args.domain || "";
		
		if (name === "ping_host") {
			const start = performance.now();
			const controller = new AbortController();
			const timeoutId = setTimeout(() => controller.abort(), 5000);
			
			// Tenter HTTP et HTTPS en parallèle pour maximiser les chances (certains routeurs filtrent le port 80)
			const fetchPromise = (protocol) => fetch(`${protocol}://${host}/`, { 
				mode: 'no-cors', 
				cache: 'no-cache', 
				signal: controller.signal 
			});

			try {
				await Promise.any([fetchPromise('http'), fetchPromise('https')]);
				clearTimeout(timeoutId);
				const latency = Math.round(performance.now() - start);
				result = { host, success: true, latency };
			} catch (err) {
				clearTimeout(timeoutId);
				const latency = Math.round(performance.now() - start);
				// Si c'est un timeout global (5s) ou proche de 5s, c'est un échec
				const timedOut = err.name === "AbortError" || (err.errors && err.errors.every(e => e.name === "AbortError")) || latency >= 4900;
				result = { 
					host, 
					success: !timedOut, 
					latency: !timedOut ? latency : null,
					error: timedOut ? "Timeout" : "Connection Refused / CORS" 
				};
			}
		} else if (name === "dns_lookup") {
			if (host === "router.lan" || host === "router" || host === "192.168.22.1") {
				result = { domain: host, canonical_name: host, ips: ["192.168.22.1"], success: true };
			} else {
				try {
					const dnsRes = await fetch(`https://cloudflare-dns.com/dns-query?name=${host}&type=A`, {
						headers: { "accept": "application/dns-json" }
					});
					const dnsData = await dnsRes.json();
					const ips = (dnsData.Answer || []).filter(a => a.type === 1).map(a => a.data);
					result = { domain: host, ips, success: ips.length > 0 };
				} catch (e) {
					result = { domain: host, error: "DNS lookup failed in browser", success: false };
				}
			}
		} else if (name === "traceroute_host") {
			result = {
				host,
				hops: [
					{ hop: 1, ip: "192.168.22.1", rtt_ms: 2 },
					{ hop: 2, ip: host, rtt_ms: 12 }
				],
				note: "Simulé par le navigateur client (raw sockets ICMP non supportées)." // i18n-ignore (tool result sent to the model)
			};
		} else if (name === "scan_local_network") {
			result = {
				hosts: [
					{ ip: "192.168.22.1", mac: "00:11:22:33:44:55" }
				],
				count: 1,
				note: "Simulé par le client (la table ARP complète de l'hôte n'est pas accessible au navigateur)." // i18n-ignore (tool result sent to the model)
			};
		}
		
		try {
			await api.post(`/ia/client-tool-response/${callId}`, result);
		} catch (e) {
			console.error("Failed to send client tool response", e);
		}
	}

	const starters = [
		{ key: 'ai_starter_tour', icon: 'map' },
		{ key: 'ai_starter_match', icon: 'trophy' },
		{ key: 'ai_starter_network', icon: 'wifi' },
		{ key: 'ai_starter_fun', icon: 'sparkles' }
	];

	async function send(skipSaveUser = false, afterCompression = false) {
		if ((!query && !pendingImage) || loading || !activeId) return;
		currentUserMsgId = null;

		// Check context budget BEFORE sending — if over 85% of available chat budget, intercept.
		// Not right after a compression: the message goes out even if the room freed is short, rather than compressing again.
		const queryTokens = Math.ceil((query || '').length / 3.5);
		if (!afterCompression && usedTokens + queryTokens > availableTokens * 0.85) {
			if (!compression.mode) {
				// Defer the message, show compression modal
				pendingQuery = query;
				compressionReason = 'auto';
				showCompressionModal = true;
				return;
			} else {
				// Auto-trigger compression using the active mode, and defer the message
				pendingQuery = query;
				await applyCompression(compression.mode);
				return;
			}
		}

		const userMsg = query || '(image)';
		const attachedPreview = pendingImagePreview;
		query = '';
		
		// Upload image if present
		let imagePath = null;
		if (pendingImage) {
			try {
				const fd = new FormData();
				fd.append('conversation_id', activeId);
				fd.append('file', pendingImage);
				const uploadRes = await api.upload('/ia/upload-image', fd);
				imagePath = uploadRes.image_path;
			} catch (e) { askConfirm($t('error'), e.message, 'error', null); loading = false; return; }
			clearPendingImage();
		}

		if (!skipSaveUser) {
			messages = [...messages, { id: Date.now(), role: 'user', content: userMsg, image_path: imagePath }];
		}
		loading = true;
		queued = false;
		queuePosition = 0;
		queueEntryId = null;

		// The answer belongs to this conversation and this message: the player may open another one meanwhile,
		// whose list must not receive it (it is reloaded from the server when they come back)
		const convId = activeId;
		const shown = () => activeId === convId;
		let bot = null;
		if (!adminOverride) {
			bot = { 
				id: Date.now()+1, 
				role: 'bot', 
				content: '', 
				think_content: '', 
				status: 'thinking', 
				model_info: null, 
				active_tool: null 
			};
			messages = [...messages, bot];
		}
		autoScrollEnabled = true;
		scrollToBottom();

		try {
			const token = localStorage.getItem('alanbix_token');
			const response = await fetch(`${API_URL}/ia/stream`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json',
					'Authorization': `Bearer ${token}`
				},
				body: JSON.stringify({
					prompt: userMsg,
					conversation_id: activeId,
					image_path: imagePath,
					skip_save_user: skipSaveUser,
					lang: $currentLang
				})
			});
			// Refused before any answer (no AI server set up, conversation gone…): say why
			if (!response.ok) {
				const detail = await response.json().then(b => b.detail).catch(() => '') || `HTTP ${response.status}`; // i18n-ignore
				throw new Error($t('ai_chat_failed', { detail }));
			}

			if (adminOverride) {
				// Under admin override, just add a system notification and reload
				messages = [...messages, { role: 'system', content: $t('ai_override_message_sent'), timestamp: new Date().toISOString() }];
			} else {
				const reader = response.body.getReader();
				const decoder = new TextDecoder("utf-8");
				let buffer = "";
				let failure = '';

				while (true) {
					const { value, done } = await reader.read();
					if (done) break;
					
					buffer += decoder.decode(value, { stream: true });
					const lines = buffer.split('\n');
					buffer = lines.pop() || "";
					
					for (let line of lines) {
						if (line.startsWith('data: ')) {
							const dataStr = line.replace('data: ', '');
							try {
								const data = JSON.parse(dataStr);
								if (data.avg_duration !== undefined) {
									avgDuration = data.avg_duration;
								}
								if (data.user_message_id) {
									currentUserMsgId = data.user_message_id;
								}
								// Model and instance metadata
								if (data.model_info) {
									bot.model_info = data.model_info;
									messages = messages;
									continue;
								}
								// Queue events (G-52)
								if (data.queued) {
									queued = true;
									queuePosition = data.position || 1;
									queueEstWait = data.estimated_wait || 0;
									queueEntryId = data.entry_id || null;
									bot.status = 'queued';
									messages = messages;
									continue;
								}
								if (data.position !== undefined && !data.done) {
									queuePosition = data.position;
									queueEstWait = data.estimated_wait || 0;
									bot.status = 'queued';
									messages = messages;
									messages = messages;
									continue;
								}
								if (data.processing) {
									queued = false;
									queuePosition = 0;
									bot.status = 'thinking';
									messages = messages;
									continue;
								}
								// Status updates (thinking, Qwen reasoning stream, tool execution)
								if (data.status) {
									bot.status = data.status;
									if (data.status === 'tool_call') {
										bot.active_tool = data.tool_name;
										if (!bot.used_tools) {
											bot.used_tools = [];
										}
										if (!bot.used_tools.includes(data.tool_name)) {
											bot.used_tools.push(data.tool_name);
										}
									}
									if (data.status === 'client_tool_call') {
										bot.active_tool = data.tool_name;
										if (!bot.used_tools) {
											bot.used_tools = [];
										}
										if (!bot.used_tools.includes(data.tool_name)) {
											bot.used_tools.push(data.tool_name);
										}
										runClientTool(data.tool_name, data.arguments, data.call_id);
									}
									if (data.status === 'thinking' && data.think_chunk) {
										bot.think_content = (bot.think_content || '') + data.think_chunk;
									}
									messages = messages;
									if (shown()) scrollToBottom();
									continue;
								}
								// The AI server answers but lacks the model: not a broken connection, say what to do
								if (data.code === 'model_missing') {
									failure = $t('ai_chat_model_missing', { model: data.model || '' });
									continue;
								}
								// The model ended without a word, even asked again without thinking
								if (data.code === 'empty_answer') {
									failure = $t('ai_chat_empty_answer');
									continue;
								}
								// The AI server went away and no other one could take over
								if (data.code === 'ai_unreachable') {
									failure = $t('ai_chat_server_down');
									continue;
								}
								// Any other failure: the bubble would vanish when the conversation reloads from the server
								// (the error is not stored), so say it the same way, with the question back in the input
								if (data.done && data.error) {
									// some errors come without a message: drop the trailing colon
									failure = $t('ai_chat_failed', { detail: (data.text || '').replace(/[\s:]+$/, '') });
									continue;
								}
								// Normal token streaming
								if (data.text) {
									if (bot.status === 'thinking' || bot.status === 'queued') {
										bot.status = 'generating';
									}
									bot.content += data.text;
									messages = messages; // trigger Svelte reactivity
									if (shown()) scrollToBottom();
								}
								if (data.done) {
									bot.status = 'done';
									if (data.meta) {
										bot.meta = data.meta;
									}
									messages = messages;
									// Update token estimate from server
									if (data.estimated_tokens && shown()) {
										usage = { estimated_tokens: data.estimated_tokens };
									}
								}
							} catch (e) {}
						}
					}
				}
				// Same path as a failed request: the question goes back in the input, to send again once fixed
				if (failure) throw new Error(failure);
			}
		} catch (e) {
			askConfirm($t('error'), e.message, 'error', null);
			// Another conversation open: keep the question in its own, to send again from there
			if (currentUserMsgId && shown()) {
				try {
					await api.delete(`/ia/message/${currentUserMsgId}`);
					query = userMsg;
				} catch (err) {
					console.error("Failed to clean up failed message from DB:", err);
				}
				currentUserMsgId = null;
			}
		} finally {
			loading = false;
			queued = false;
			queuePosition = 0;
			queueEntryId = null;
			await selectConversation(activeId);
		}
	}

	function handleInputKeydown(e) {
		// touch keyboard: Enter adds a line, the send button sends
		if (e.key === 'Enter' && !e.shiftKey && !isTouchKeyboard()) {
			e.preventDefault();
			send();
		}
	}

	function fitTextarea(el) {
		if (!el) return;
		// Empty: back to the CSS height (a wrapped placeholder would count in scrollHeight)
		if (!el.value) { el.style.height = ''; return; }
		el.style.height = 'auto';
		const maxHeight = 6 * 1.5 * 16; // ~6 lines
		el.style.height = Math.min(el.scrollHeight, maxHeight) + 'px';
	}

	function autoResizeTextarea(e) {
		fitTextarea(e.target);
	}

	// The code also empties or fills the input (sending, question put back after a failure, editing):
	// refit then too, or the field keeps the height of the message just sent
	$: query, tick().then(() => fitTextarea(textareaRef));
</script>

<svelte:window bind:innerWidth />

<div class="ai-wrap">
<header class="ai-header"><h1 class="title-premium page-title-icon"><Icon name="bot" size={22} /> {$t('nav_ai_assistant')}</h1></header>
<div class="ai-page flex-row" use:fitPane>
	<!-- Admin Notification Banner -->
	{#if adminNotification}
		<div class="admin-notif" on:click={goToNotifiedConv}>
			<span class="admin-notif-icon">🛡️</span>
			<span class="admin-notif-text">
				{@html $t("ai_banner_sent", { admin: adminNotification.admin_name })}
			</span>
			<button class="admin-notif-btn">{$t("ai_banner_sent").includes("Voir") ? "Voir →" : $t("ai_banner_view")}</button>
			<button class="admin-notif-close" on:click|stopPropagation={dismissNotification}>✕</button>
		</div>
	{/if}
	<!-- Sidebar: Conversation History -->
	<aside class="chat-sidebar glass" class:empty={conversations.length === 0}>
		{#if conversations.length > 0}
		<button class="btn-primary w-full" on:click={newConversation} disabled={iaBlocked}>{$t("ai_btn_new_chat")}</button>
		{/if}
		<div class="conv-list">
			{#each conversations as conv}
				<div class="conv-item {activeId === conv.id ? 'active' : ''}" class:unread={conv.has_new_messages}>
					<button class="conv-btn" on:click={() => {
						conv.has_new_messages = false;
						conv.unread_count = 0;
						conversations = conversations;
						selectConversation(conv.id, true);
					}}>
						<span class="icon">💬</span>
						<span class="title" title={conv.title}>{conv.title}</span>
						{#if conv.has_new_messages}
							<span class="unread-badge">{$t("dash_stat_new")}</span>
						{/if}
					</button>
					<button class="btn-icon rename-btn" on:click|stopPropagation={() => openRename(conv)} title={$t('ai_tooltip_rename')}>✏️</button>
					<button class="btn-icon delete-btn" on:click={() => deleteConversation(conv.id)}>❌</button>
				</div>
			{/each}
		</div>
	</aside>

	<!-- Main: Chat Window -->
	<main class="chat-main glass">
		<!-- Mobile AI top bar (<= 900px) -->
		<div class="ai-mobile-top-bar glass">
			<button class="ai-top-btn" on:click={() => showMobileHistory = true} title={$t('ai_history_btn')}>
				<Icon name="clock" size={13} /> <span>{$t('ai_history_btn')} ({conversations.length})</span>
			</button>
			<button class="ai-top-btn" on:click={newConversation} disabled={iaBlocked} title={$t('ai_new_chat_btn')}>
				<Icon name="plus" size={13} /> <span>{$t('ai_new_chat_btn')}</span>
			</button>
			{#if !userObj?.is_admin && !iaBlocked && iaConfig.call_admin_button_enabled !== false}
				<button class="ai-top-btn call-admin" on:click={checkAndOpenCallAdmin} title={$t('ai_call_admin_btn')}>
					<Icon name="bell" size={13} /> <span>{$t('ai_call_admin_btn')}</span>
				</button>
			{/if}
		</div>

		{#if activeId}
			<header class="flex-row justify-between items-center">
				<div class="flex-col">
					<div class="flex-row items-center gap-4">
						<h2>{conversations.find(c => c.id === activeId)?.title}</h2>
						{#if compression.mode}
							<div class="compression-badge" title={$t('ai_compression_tooltip')}>
								🗜️ {compression.mode}
							</div>
						{/if}
						<div class="rag-status">
							<span class="pulse"></span> {$t("ai_status_active")}
						</div>
					</div>
					<div class="usage-bar mt-1">
						<div class="flex-row justify-between">
							<span class="text-xs text-dim" style="white-space: nowrap;">{$t("ai_label_context")} {tokenPct}% ({usedTokens} / {$t('ai_tokens_count', { n: availableTokens })})</span>
							{#if tokenPct > 80}
								<span class="text-xs text-danger warning-text" style="white-space: nowrap;">{$t("ai_context_limit")}</span>
							{/if}
						</div>
						<div class="progress-bg">
							<div class="progress-fill {tokenPct > 90 ? 'danger-fill' : tokenPct > 75 ? 'warning-fill' : ''}" style="width: {tokenPct}%"></div>
						</div>
					</div>
				</div>
				<div class="flex-row gap-2">
					<button class="btn-sentinel" on:click={() => { compressionReason = 'manual'; showCompressionModal = true; }} title={$t('ai_btn_context_tooltip')} disabled={iaBlocked}>
						{$t("ai_btn_context_label")}
					</button>
				</div>
			</header>

		{#if showRenameModal}
			<div class="modal-overlay" on:click|self={() => showRenameModal = false}>
				<div class="modal-content glass rename-modal">
					<h3>{$t('ai_rename_modal_title')}</h3>
					<div class="rename-input-row">
						<input
							class="rename-input"
							type="text"
							bind:value={renameTitle}
							placeholder={$t('ai_rename_placeholder')}
							maxlength="100"
							on:keydown={e => e.key === 'Enter' && saveRename()}
							autofocus
						/>
						<button
							class="btn-suggest"
							on:click={suggestTitle}
							disabled={renameSuggesting}
							title={$t('ai_rename_suggest')}
						>
							{#if renameSuggesting}
								<span class="spin">⏳</span> {$t('ai_rename_suggesting')}
							{:else}
								✨ {$t('ai_rename_suggest')}
							{/if}
						</button>
					</div>
					<div class="flex-row justify-end mt-4" style="gap:0.5rem">
						<button class="btn-secondary" on:click={() => showRenameModal = false}>{$t('ai_rename_cancel')}</button>
						<button class="btn-primary" on:click={saveRename} disabled={!renameTitle.trim()}>{$t('ai_rename_save')}</button>
					</div>
				</div>
			</div>
		{/if}

		{#if showCompressionModal}
				<div class="modal-overlay">
					<div class="modal-content glass">
						{#if compressionReason === 'auto'}
							<h3>{$t("ai_context_full")}</h3>
							<p class="text-dim text-sm mb-4">{$t("ai_context_full_desc")}</p>
							{#if pendingQuery}
								<div class="pending-msg-preview">
									<span class="pending-label">{$t("ai_pending_message")}</span>
									<span class="pending-text">{pendingQuery.length > 80 ? pendingQuery.slice(0, 80) + '…' : pendingQuery}</span>
								</div>
							{/if}
						{:else}
							<h3>{$t("ai_btn_context_tooltip")}</h3>
							<p class="text-dim text-sm mb-4">{$t("ai_context_free_options")}</p>
						{/if}
						
						<div class="flex-col gap-2">
							<button class="comp-btn" on:click={() => applyCompression('truncate')}>
								<strong>{$t("ai_context_option_truncate")}</strong>
								<span class="text-xs text-dim">{$t("ai_context_option_truncate_desc")}</span>
							</button>
							<button class="comp-btn primary-outline" on:click={() => applyCompression('summary')}>
								<strong>{$t("ai_context_option_summary")}</strong>
								<span class="text-xs text-dim">{$t("ai_context_option_summary_desc")}</span>
							</button>
						</div>
						
						<div class="flex-row justify-end mt-4">
							<button class="btn-secondary" on:click={() => { showCompressionModal = false; if (pendingQuery) { query = pendingQuery; pendingQuery = ''; } }}>{$t("info_btn_cancel")}</button>
						</div>
					</div>
				</div>
			{/if}

			<div class="messages-container" bind:this={chatContainer} on:scroll={handleScroll} on:touchstart={() => userMoved = true} on:wheel={() => userMoved = true}>
				{#if autoCompressNotif}
					<div class="auto-compress-notif">
						<span>🗜️</span>
						<span>{$t("ai_notif_compressed")}</span>
					</div>
				{/if}
				{#each messages as msg, idx}
					{#if idx === firstUnreadIdx}
						<div class="unread-separator">
							<span class="unread-separator-line"></span>
							<span class="unread-separator-text">{$t('chat_new_messages')}</span>
							<span class="unread-separator-line"></span>
						</div>
					{/if}
					{#if idx === compressionInsertIdx && compression.mode}
						<div class="msg-wrapper system">
							<div class="msg-row system">
							<div class="avatar">🗜️</div>
							<div class="msg-content glass context-block">
								<details class="context-details">
									<summary class="context-summary">
										<span class="context-label">{$t("ai_context_compressed", { mode: compression.mode })}</span>
										<span class="context-size">{compression.context ? $t('ai_tokens_count', { n: Math.ceil(compression.context.length / 3.5) }) : '⚠️ ' + $t('ai_context_empty_short')}</span>
										{#if !iaBlocked}
											<button class="action-btn" on:click|stopPropagation={startEditContext} title={$t('ai_tooltip_edit')}>✏️</button>
										{/if}
									</summary>
									{#if editingContext}
										<textarea class="edit-textarea" bind:value={editContextText} use:autoResize></textarea>
										<div class="edit-actions">
											<button class="btn-xs-save" on:click={saveContextEdit}>✓ {$t('info_btn_save')}</button>
											<button class="btn-xs-cancel" on:click={() => editingContext = false}>✕ {$t("info_btn_cancel")}</button>
										</div>
									{:else}
										{#if compression.context}
											<div class="context-text">{compression.context}</div>
										{:else}
											<div class="context-text" style="opacity:0.5;font-style:italic">{$t("ai_context_empty")}</div>
										{/if}
									{/if}
								</details>
							</div>
						</div>
						</div>
					{/if}
					<div class="msg-wrapper {msg.role}">
						<div class="msg-row {msg.role}">
							<div class="avatar avatar-shape-{userObj?.avatar_shape || 'circle'}">
								{#if msg.role === 'bot'}
									<AlanbixFace size={38} />
								{:else if msg.role === 'admin'}
									🛡️
								{:else if msg.role === 'user' && userObj?.avatar_url}
									<img src={userObj.avatar_url} alt="" class="avatar-img" />
								{:else}
									👤
								{/if}
							</div>
							<div class="msg-content glass {msg.role === 'admin' ? 'admin-msg' : ''}"
								class:thinking-active={msg.role === 'bot' && idx === messages.length - 1 && loading && !queued && !compressing && (msg.status === 'thinking' || msg.status === 'tool_call')}
								class:pulse-progress={msg.role === 'bot' && idx === messages.length - 1 && loading && !queued && !compressing && ((msg.status === 'thinking' && elapsedTime >= avgDuration) || msg.status === 'tool_call')}
								style="--progress-percent: {Math.min(100, (elapsedTime / (avgDuration || 15)) * 100)}%;">
								{#if msg.role === 'admin'}
									<div class="admin-badge">{$t('ai_admin_badge')}</div>
								{/if}
								{#if msg.role === 'bot'}
									{@const modelInfo = msg.model_info || (msg.meta && msg.meta.model_info)}
									{@const usedTools = msg.used_tools || (msg.meta && msg.meta.used_tools)}
									{@const msgDuration = msg.meta?.duration}
									<div class="bot-meta">
										{#if msg.timestamp}
											<span class="msg-time" title={new Date(msg.timestamp.endsWith('Z') ? msg.timestamp : msg.timestamp + 'Z').toLocaleString('fr-FR')}>🕐 {formatMsgTime(msg.timestamp)}</span>
										{/if}
										{#if idx === messages.length - 1 && loading && !queued && !compressing && (msg.status === 'thinking' || msg.status === 'tool_call')}
											<span class="status-badge timer-badge">⏱️ {elapsedTime.toFixed(1)}s / {avgDuration.toFixed(1)}s</span>
										{:else if msgDuration !== undefined && msgDuration !== null}
											<span class="status-badge timer-badge" title={$t('ai_response_time_tooltip')}>⏱️ {msgDuration.toFixed(1)}s</span>
										{/if}
										{#if modelInfo}
											<span class="model-badge">🤖 {modelInfo.model} ({modelInfo.instance})</span>
										{/if}
										{#if msg.status === 'queued'}
											<span class="status-badge queued">{$t("ai_status_queued")}</span>
										{:else if msg.status === 'tool_call'}
											<span class="status-badge tool">{$t("ai_status_tool_running", { tool: msg.active_tool || 'Consultation' })}</span>
										{:else if msg.status === 'thinking'}
											<span class="status-badge thinking">{$t("ai_status_thinking")}</span>
										{/if}
										{#if usedTools && usedTools.length > 0}
											{#each usedTools as tool}
												<span class="status-badge tool finished">🛠️ {tool}</span>
											{/each}
										{/if}
									</div>
								{/if}
								{#if editingMsgId === msg.id}
									<textarea class="edit-textarea" bind:value={editingMsgContent} use:autoResize></textarea>
									<div class="edit-actions">
										<button class="btn-xs-save" on:click={() => saveEdit(msg)}>✓ {$t('info_btn_save')}</button>
										<button class="btn-xs-cancel" on:click={cancelEdit}>✕</button>
									</div>
								{:else}
									{#if msg.role === 'bot' && msg.think_content}
										<details class="think-details" open={msg.status === 'thinking'}>
											<summary class="think-summary">
												<span>{$t("ai_thinking_process")}</span>
											</summary>
											<div class="think-text">{msg.think_content}</div>
										</details>
									{/if}
									{#if msg.role === 'bot' || msg.role === 'admin'}
										{#if msg.content}
											<div class="markdown-body">{@html parseMd(msg.content)}</div>
										{/if}
									{:else}
										<div class="markdown-body user-text">{@html escapeHtml(msg.content).replace(/\n/g, '<br>')}</div>
									{/if}
									{#if msg.image_path}
										<div class="msg-image">
											<img src="{API_URL}/data/{msg.image_path}" alt="{$t('ai_attached_image')}" on:click={() => window.open(API_URL + '/data/' + msg.image_path, '_blank')} />
										</div>
									{/if}
									{#if msg.content === '' && loading && msg.role === 'bot' && msg.id === messages[messages.length-1].id}
										<span class="typing-indicator" class:typing-fade-in={typingFade} class:typing-fade-out={!typingFade}>{compressing ? $t("ai_compressing") : queued ? $t("ai_queue_position", { pos: queuePosition }) : typingText}</span>
									{/if}
								{/if}
								{#if msg.role !== 'bot' && msg.timestamp}
									<span class="msg-time user-time" title={new Date(msg.timestamp.endsWith('Z') ? msg.timestamp : msg.timestamp + 'Z').toLocaleString('fr-FR')}>🕐 {formatMsgTime(msg.timestamp)}</span>
								{/if}
							</div>
						</div>
						{#if !iaBlocked}
							<div class="msg-actions">
								{#if !adminOverride}
									{#if msg.role === 'user'}
										<button class="action-btn" on:click={() => editMsg(msg)} title={$t('ai_tooltip_edit')}>✏️</button>
										<button class="action-btn" on:click={() => retryFromMsg(msg)} title={$t('ai_tooltip_retry')}>🔄</button>
									{/if}
									{#if msg.role === 'bot' && idx === messages.length - 1}
										<button class="action-btn" on:click={regenerate} title={$t('ai_tooltip_regenerate')}>🔄</button>
									{/if}
								{/if}
								{#if msg.role !== 'admin'}
									<button class="action-btn" on:click={() => deleteMsg(msg.id)} title={$t('ai_tooltip_delete')}>🗑️</button>
								{/if}
							</div>
						{/if}
					</div>
				{/each}
				{#if messages.length === 0 && !loading}
					<!-- Starter questions on an empty conversation: a way in for players discovering the assistant -->
					<div class="starters">
						<p class="starters-title">{$t('ai_starters_title')}</p>
						<div class="starters-grid">
							{#each starters as s (s.key)}
								<button type="button" class="starter" disabled={iaBlocked || busyOtherConv} on:click={() => { query = $t(s.key); send(); }}>
									<Icon name={s.icon} size={16} /><span>{$t(s.key)}</span>
								</button>
							{/each}
						</div>
					</div>
				{/if}
				{#if compressionInsertIdx >= messages.length && compression.mode}
					<div class="msg-wrapper system">
						<div class="msg-row system">
							<div class="avatar">🗜️</div>
							<div class="msg-content glass context-block">
								<details class="context-details">
									<summary class="context-summary">
										<span class="context-label">{$t("ai_context_compressed", { mode: compression.mode })}</span>
										<span class="context-size">{compression.context ? $t('ai_tokens_count', { n: Math.ceil(compression.context.length / 3.5) }) : '⚠️ ' + $t('ai_context_empty_short')}</span>
										{#if !iaBlocked}
											<button class="action-btn" on:click|stopPropagation={startEditContext} title={$t('ai_tooltip_edit')}>✏️</button>
										{/if}
									</summary>
									{#if editingContext}
										<textarea class="edit-textarea" bind:value={editContextText} use:autoResize></textarea>
										<div class="edit-actions">
											<button class="btn-xs-save" on:click={saveContextEdit}>✓ {$t('info_btn_save')}</button>
											<button class="btn-xs-cancel" on:click={() => editingContext = false}>✕ {$t("info_btn_cancel")}</button>
										</div>
									{:else}
										{#if compression.context}
											<div class="context-text">{compression.context}</div>
										{:else}
											<div class="context-text" style="opacity:0.5;font-style:italic">{$t("ai_context_empty")}</div>
										{/if}
									{/if}
								</details>
							</div>
						</div>
					</div>
				{/if}
				{#if compressing}
					<div class="msg-wrapper system">
						<div class="msg-row system">
							<div class="avatar">🗜️</div>
							<div class="msg-content glass context-block" style="text-align:center">
								<span class="typing-indicator">{$t("ai_compressing")}</span>
							</div>
						</div>
					</div>
				{/if}
			</div>

			{#if showScrollToBottom}
				<button class="scroll-to-bottom-btn glass" type="button" on:click={() => { autoScrollEnabled = true; scrollToBottom(); }}>
					👇 {$t('chat_scroll_to_bottom')}
				</button>
			{/if}


			{#if adminOverride}
				<div class="admin-takeover-banner">
					<span class="takeover-icon">🛡️</span>
					<span class="takeover-text">{$t("ai_admin_banner")}</span>
				</div>
			{/if}

			{#if iaBlocked}
				<div class="ia-blocked-banner">
					<span class="takeover-icon">🚫</span>
					<span class="blocked-text">{$t("ai_blocked")}</span>
				</div>
			{/if}

			{#if queued && queuePosition > 0}
				<div class="queue-banner">
					<div class="queue-banner-content">
						<span class="queue-icon">⏳</span>
						<div class="queue-info">
							<span class="queue-label">{@html $t("ai_queue_position_banner", { pos: queuePosition })}</span>
							{#if queueEstWait > 0}
								<span class="queue-wait">{$t("ai_queue_estimated", { time: queueEstWait })}</span>
							{/if}
						</div>
						<button class="queue-cancel-btn" on:click={cancelQueue} title={$t('common_cancel')}>❌ {$t("info_btn_cancel")}</button>
					</div>
					<div class="queue-progress-bg">
						<div class="queue-progress-fill"></div>
					</div>
				</div>
			{/if}

			<p class="privacy-note">{$t("ai_privacy_note")}</p>
			<form class="input-area" class:input-disabled={loading || busyOtherConv} on:submit|preventDefault={() => send()}>
				{#if pendingImagePreview}
					<div class="pending-image-preview">
						<img src={pendingImagePreview} alt={$t('chat_preview_alt')} />
						<button type="button" class="preview-clear" on:click={clearPendingImage}>✕</button>
					</div>
				{/if}
				<div class="input-row">
					<input type="file" accept="image/*" bind:this={fileInput} on:change={handleFileSelect} style="display:none" />
					<button type="button" class="btn-attach" on:click={() => fileInput?.click()} title={$t('ai_input_tooltip_attach')} disabled={iaBlocked || loading || busyOtherConv}><Icon name="paperclip" size={16} /></button>
					<textarea
						bind:this={textareaRef}
						bind:value={query}
						placeholder={iaBlocked ? $t('ai_input_blocked') : busyOtherConv ? $t('ai_input_busy_other') : loading ? $t('ai_input_generating') : (isMobile ? $t('ai_input_placeholder_mobile') : $t('ai_input_placeholder'))}
						disabled={loading || iaBlocked || busyOtherConv}
						title={busyOtherConv ? $t('ai_input_title_busy') : loading ? $t('ai_input_title_wait') : ''}
						on:paste={handlePaste}
						on:keydown={handleInputKeydown}
						on:input={autoResizeTextarea}
						rows="1"
						class="chat-textarea"
					></textarea>
					{#if loading}
						<button class="btn-stop" type="button" on:click={cancelQueue} title={$t('ai_tooltip_stop')}>{$t("ai_stop")}</button>
					{:else if busyOtherConv}
						<button class="btn-stop" type="button" on:click={async () => { await cancelQueue(); busyOtherConv = false; }} title={$t('ai_tooltip_cancel')}>{$t("ai_release")}</button>
					{:else}
						{#if !userObj?.is_admin && !iaBlocked && iaConfig.call_admin_button_enabled !== false && messages.some(m => m.role === 'assistant' || m.role === 'bot')}
							<button type="button" class="btn-call-admin" title={$t('ai_call_admin_button')} on:click={checkAndOpenCallAdmin}>📣</button>
						{/if}
						<button class="btn-primary" type="submit" on:mousedown|preventDefault disabled={iaBlocked}>{$t("ai_btn_send")}</button>
					{/if}
				</div>
			</form>
		{:else}
			<div class="empty-chat flex-col center">
				<div class="large-icon"><Icon name="bot" size={40} /></div>
				<h2>{$t("ai_welcome_title")}</h2>
				<p class="text-dim">{$t("ai_welcome_desc")}</p>
				<button class="btn-primary" on:click={newConversation}>{$t("ai_welcome_start")}</button>
			</div>
		{/if}
	</main>

	{#if showMobileHistory}
		<!-- svelte-ignore a11y-click-events-have-key-events -->
		<!-- svelte-ignore a11y-no-static-element-interactions -->
		<div class="mobile-drawer-overlay" on:click|self={() => showMobileHistory = false}>
			<div class="mobile-history-drawer glass animate-in">
				<div class="drawer-header">
					<h3>🕘 {$t('ai_history_btn')} ({conversations.length})</h3>
					<button class="btn-icon" on:click={() => showMobileHistory = false}>✕</button>
				</div>
				<button class="btn-primary w-full mb-3" on:click={() => { showMobileHistory = false; newConversation(); }} disabled={iaBlocked}>
					➕ {$t("ai_btn_new_chat")}
				</button>
				<div class="drawer-conv-list">
					{#each conversations as conv}
						<div class="conv-item {activeId === conv.id ? 'active' : ''}" class:unread={conv.has_new_messages}>
							<button class="conv-btn" on:click={() => {
								conv.has_new_messages = false;
								conv.unread_count = 0;
								conversations = conversations;
								selectConversation(conv.id, true);
								showMobileHistory = false;
							}}>
								<span class="icon">💬</span>
								<span class="title" title={conv.title}>{conv.title}</span>
								{#if conv.has_new_messages}
									<span class="unread-badge">{$t("dash_stat_new")}</span>
								{/if}
							</button>
							<button class="btn-icon rename-btn" on:click|stopPropagation={() => openRename(conv)} title={$t('ai_tooltip_rename')}>✏️</button>
							<button class="btn-icon delete-btn" on:click={() => deleteConversation(conv.id)}>❌</button>
						</div>
					{:else}
						<div class="empty-drawer-text text-dim text-sm text-center py-4">{$t('ai_no_conversations')}</div>
					{/each}
				</div>
			</div>
		</div>
	{/if}
</div>
</div>

<Modal 
	bind:show={showModal} 
	title={modalTitle} 
	message={modalMessage} 
	type={modalType} 
	onConfirm={modalConfirmCallback} 
/>

{#if showCallAdminModal}
	<div class="call-admin-overlay" on:click|self={() => showCallAdminModal = false}>
		<div class="call-admin-modal glass">
			<h3>📣 {$t('ai_call_admin_modal_title')}</h3>
			<p class="text-dim" style="font-size:0.85rem;margin:0">{$t('ai_call_admin_modal_reason')}</p>
			<p class="text-dim" style="font-size:0.75rem;margin:0.1rem 0 0.75rem 0;color:var(--warning,#f97316)">
				{$t('ai_call_admin_cooldown_hint', { cooldown: iaConfig.call_admin_cooldown_minutes || 30, limit: iaConfig.call_admin_daily_limit || 3 })}
			</p>
			<textarea
				bind:value={callAdminReason}
				placeholder={$t('ai_call_admin_modal_reason_placeholder')}
				rows="4"
				class="edit-textarea"
				autofocus
			></textarea>
			<div class="flex-row" style="gap:0.5rem;margin-top:0.75rem;justify-content:flex-end">
				<button class="btn-secondary" type="button" on:click={() => showCallAdminModal = false}>{$t('cancel')}</button>
				<button class="btn-primary" type="button" disabled={!callAdminReason.trim() || callAdminLoading} on:click={callAdmin}>
					{callAdminLoading ? '...' : $t('ai_call_admin_modal_submit')}
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	.privacy-note { margin: 0; padding: 0.25rem 1rem 0; font-size: 0.72rem; line-height: 1.35; color: var(--text-muted); text-align: center; }
	.ai-wrap { height: 100%; display: flex; flex-direction: column; gap: 1rem; }
	.ai-header { flex-shrink: 0; min-height: 0; padding: 0; background: none; border: none; box-shadow: none; }
	.ai-page { flex: 1; min-height: 0; gap: 1.25rem; align-items: stretch; }
	/* No history yet: the welcome panel takes the whole width */
	.chat-sidebar.empty { display: none; }
	.chat-sidebar { width: 280px; min-width: 280px; max-width: 280px; flex-shrink: 0; padding: 1.5rem; display: flex; flex-direction: column; gap: 1.5rem; }
	.conv-list { display: flex; flex-direction: column; gap: 0.5rem; overflow-y: auto; }
	
	.conv-item { 
		display: flex; align-items: center; justify-content: space-between;
		background: transparent; border: 1px solid transparent; color: var(--text-dim);
		border-radius: var(--radius-md); transition: all 0.2s;
	}
	.conv-item:hover { background: var(--accent-soft); }
	.conv-item.active { background: var(--accent-soft); border-color: var(--accent); color: var(--text-main); }
	.conv-item.unread {
		border-color: rgba(16, 185, 129, 0.4);
		background: rgba(16, 185, 129, 0.05);
		color: var(--text-main);
	}
	.conv-item.unread:hover {
		background: rgba(16, 185, 129, 0.1);
	}
	
	.conv-btn { 
		display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; 
		background: none; border: none; color: inherit; cursor: pointer; flex: 1; min-width: 0; text-align: left; overflow: hidden;
	}
	.conv-btn .title { flex: 1; min-width: 0; font-size: 0.82rem; white-space: normal; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; line-height: 1.3; }
	
	.unread-badge {
		background: var(--success);
		color: white;
		font-size: 0.65rem;
		font-weight: 700;
		padding: 0.15rem 0.4rem;
		border-radius: 4px;
		text-transform: uppercase;
		letter-spacing: 0.5px;
		margin-left: auto;
		flex-shrink: 0;
	}

	.delete-btn { opacity: 0; padding: 0.5rem; font-size: 0.8rem; flex-shrink: 0; }
	.rename-btn { opacity: 0; padding: 0.5rem; font-size: 0.78rem; flex-shrink: 0; background: none; border: none; cursor: pointer; color: var(--text-muted); transition: opacity 0.2s, color 0.2s; }
	.conv-item:hover .delete-btn { opacity: 1; }
	.conv-item:hover .rename-btn { opacity: 1; }
	.rename-btn:hover { color: var(--accent); }

	.chat-main { flex-grow: 1; display: flex; flex-direction: column; position: relative; overflow: hidden; }
	header { padding: 1.2rem 2rem; border-bottom: 1px solid var(--glass-border); min-height: 90px; }
	header h2 { font-size: 1rem; line-height: 1.3; max-width: 280px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; word-break: break-word; }
	.items-center { align-items: center; }
	.gap-4 { gap: 1rem; }
	.mt-1 { margin-top: 0.25rem; }
	
	.usage-bar { display: flex; flex-direction: column; gap: 0.35rem; width: 300px; }
	.progress-bg { height: 6px; background: var(--surface-sunken); border-radius: 3px; overflow: hidden; box-shadow: inset 0 1px 3px rgba(0,0,0,0.15); }
	.progress-fill { height: 100%; background: linear-gradient(90deg, var(--accent), #8b5cf6); transition: width 0.3s ease-out; }
	.danger-fill { background: linear-gradient(90deg, var(--warning), var(--danger)); }
	.warning-text { color: var(--danger); }

	.compression-badge {
		font-size: 0.72rem; background: rgba(16,185,129,0.15); border: 1px solid var(--success); 
		color: var(--success); border-radius: var(--radius-sm); padding: 0.1rem 0.5rem; display: inline-flex; 
		align-items: center; gap: 0.3rem;
	}
	.revert-btn { background: none; border: none; cursor: pointer; color: inherit; padding: 0; font-size: 0.85rem; }

	/* Rename modal */
	.rename-modal { width: 420px; }
	.rename-modal h3 { margin-bottom: 1rem; font-size: 1rem; }
	.rename-input-row { display: flex; gap: 0.5rem; align-items: stretch; }
	.rename-input {
		flex: 1; background: var(--surface-sunken); border: 1px solid var(--glass-border);
		border-radius: var(--radius-md); padding: 0.55rem 0.75rem; color: var(--text-main);
		font-size: 0.9rem; font-family: inherit; outline: none; transition: border-color 0.2s;
	}
	.rename-input:focus { border-color: var(--accent); }
	.btn-suggest {
		padding: 0.5rem 0.9rem; background: rgba(139,92,246,0.12); border: 1px solid rgba(139,92,246,0.3);
		border-radius: var(--radius-md); color: #a78bfa; font-size: 0.8rem; font-weight: 600;
		cursor: pointer; white-space: nowrap; transition: all 0.2s; flex-shrink: 0;
		display: flex; align-items: center; gap: 0.3rem;
	}
	.btn-suggest:hover:not(:disabled) { background: rgba(139,92,246,0.22); border-color: rgba(139,92,246,0.5); }
	.btn-suggest:disabled { opacity: 0.55; cursor: not-allowed; }
	.spin { display: inline-block; animation: spin 1s linear infinite; }
	@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

	.btn-sentinel { 
		padding: 0.6rem 1rem; background: var(--hover-tint); 
		border: 1px solid var(--glass-border); border-radius: var(--radius-md); color: var(--text-dim);
		font-size: 0.75rem; font-weight: 700; cursor: pointer; display: flex; align-items: center; gap: 0.5rem;
		transition: all 0.2s;
	}
	.btn-sentinel:hover { background: var(--accent-soft); border-color: var(--accent); color: var(--text-main); }
	.btn-sentinel.danger:hover { background: rgba(239, 68, 68, 0.2); border-color: var(--danger); color: var(--danger); }

	.rag-status { font-size: 0.75rem; color: var(--text-dim); display: flex; align-items: center; gap: 0.4rem; }
	.pulse { 
		width: 8px; height: 8px; background: #10b981; border-radius: 50%; 
		box-shadow: 0 0 10px #10b981; animation: pulse 2s infinite; will-change: opacity;
	}
	@keyframes pulse {
		0%, 100% { opacity: 1; }
		50% { opacity: 0.3; }
	}

	.messages-container { flex-grow: 1; padding: 2rem; overflow-y: auto; display: flex; flex-direction: column; gap: 1.5rem; }
	
	.msg-wrapper { display: flex; flex-direction: column; gap: 0.25rem; max-width: 80%; }
	.msg-wrapper.user { align-self: flex-end; align-items: flex-end; }
	.msg-wrapper.bot { align-self: flex-start; align-items: flex-start; }

	.msg-row { display: flex; gap: 1rem; }
	.msg-row.user { flex-direction: row-reverse; }
	
	.avatar { width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; font-size: 1.2rem; overflow: hidden; border-radius: 50%; }
	.avatar-img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; }
	.msg-content { padding: 0.9rem 1.15rem; font-size: 0.95rem; line-height: 1.5; white-space: pre-wrap; }
	.user .msg-content { background: var(--accent-solid); color: white; border-radius: var(--radius-lg) var(--radius-lg) var(--radius-sm) var(--radius-lg); border: 1px solid rgba(255,255,255,0.12); }
	.bot .msg-content { background: var(--glass-bg); border-radius: var(--radius-lg) var(--radius-lg) var(--radius-lg) var(--radius-sm); border: 1px solid var(--glass-border); color: var(--text-main); }

	.msg-actions { opacity: 0; display: flex; gap: 0.5rem; padding: 0 0.5rem; transition: opacity 0.2s; }
	.msg-wrapper:hover .msg-actions { opacity: 1; }
	.action-btn { background: none; border: none; cursor: pointer; font-size: 0.8rem; filter: grayscale(1); transition: filter 0.2s; }
	.action-btn:hover { filter: grayscale(0); }
	
	.typing-indicator { font-style: italic; opacity: 0.6; transition: opacity 0.2s ease; }
	.typing-fade-in { opacity: 0.6; }
	.typing-fade-out { opacity: 0; }

	.input-area { padding: 1.5rem 2rem; display: flex; gap: 1rem; border-top: 1px solid var(--glass-border); transition: opacity 0.3s; }
	.input-area.input-disabled { opacity: 0.55; }
	.input-area.input-disabled .chat-textarea { cursor: not-allowed; background: var(--surface-sunken); }
	.input-area .chat-textarea { flex-grow: 1; }
	.btn-stop {
		padding: 0.6rem 1.2rem; font-size: 0.85rem; font-weight: 700;
		color: #ef4444; background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.35);
		border-radius: var(--radius-md); cursor: pointer; transition: all 0.2s;
		white-space: nowrap; display: flex; align-items: center; gap: 0.3rem;
	}
	.btn-stop:hover { background: rgba(239,68,68,0.2); border-color: #ef4444; }
	
	.empty-chat { flex-grow: 1; justify-content: center; text-align: center; }
	.large-icon { font-size: 4rem; margin-bottom: 1rem; }
	.w-full { width: 100%; }
	.center { align-items: center; }

	.modal-overlay { position: absolute; inset: 0; background: var(--overlay-bg); z-index: 100; display: flex; align-items: center; justify-content: center; }
	.modal-content { width: 450px; padding: 2rem; border-radius: var(--radius-xl); border: 1px solid var(--glass-border); background: var(--bg-secondary) !important; }
	.comp-btn { 
		display: flex; flex-direction: column; align-items: flex-start; gap: 0.2rem; 
		padding: 0.8rem 1rem; background: var(--hover-tint); border: 1px solid var(--glass-border);
		border-radius: var(--radius-md); cursor: pointer; transition: all 0.2s; text-align: left; color: var(--text-main);
	}
	.comp-btn:hover { background: var(--accent-soft); border-color: var(--accent); }
	.comp-btn.primary-outline { border-color: var(--accent); background: rgba(59, 130, 246, 0.1); }
	.comp-btn.primary-outline:hover { background: rgba(59, 130, 246, 0.2); }

	.edit-textarea { width: 100%; display: block; box-sizing: border-box; margin: 0.5rem 0 0 0; background: var(--bg-primary); border: 1px solid var(--glass-border); border-radius: var(--radius-md); padding: 0.5rem; color: var(--text-main); font-size: 0.85rem; resize: vertical; font-family: inherit; }
	.edit-actions { display: flex; gap: 0.3rem; margin-top: 0.3rem; }
	.btn-xs-save { background: rgba(16,185,129,0.15); border: 1px solid rgba(16,185,129,0.3); color: #10b981; border-radius: 6px; padding: 0.2rem 0.6rem; font-size: 0.7rem; font-weight: 700; cursor: pointer; }
	.btn-xs-save:hover { background: rgba(16,185,129,0.3); }
	.btn-xs-save.accent { background: rgba(59,130,246,0.15); border-color: rgba(59,130,246,0.3); color: var(--accent); }
	.btn-xs-save.accent:hover { background: rgba(59,130,246,0.3); }
	.btn-xs-cancel { background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: var(--danger); border-radius: 6px; padding: 0.2rem 0.5rem; font-size: 0.7rem; cursor: pointer; }
	.btn-xs-cancel:hover { background: rgba(239,68,68,0.2); }
	
	/* High contrast overrides inside the blue user message bubble */
	.user .btn-xs-save { background: #10b981; border-color: #10b981; color: white; }
	.user .btn-xs-save:hover { background: #059669; border-color: #059669; }
	.user .btn-xs-cancel { background: #ef4444; border-color: #ef4444; color: white; }
	.user .btn-xs-cancel:hover { background: #dc2626; border-color: #dc2626; }

	/* Compressed context block */
	.msg-wrapper.system { align-self: stretch; max-width: 100%; }
	.msg-row.system { flex-direction: row; }
	.context-block { width: 100%; background: rgba(16,185,129,0.06) !important; border-color: rgba(16,185,129,0.2) !important; border-radius: var(--radius-lg) !important; }
	.context-details { width: 100%; }
	.context-details summary { list-style: none; cursor: pointer; }
	.context-details summary::-webkit-details-marker { display: none; }
	.context-summary { display: flex; align-items: center; gap: 0.5rem; padding: 0.2rem 0; }
	.context-summary::before { content: '▶'; font-size: 0.6rem; color: #10b981; transition: transform 0.2s; }
	.context-details[open] .context-summary::before { transform: rotate(90deg); }
	.context-label { font-size: 0.7rem; font-weight: 700; color: #10b981; text-transform: uppercase; letter-spacing: 0.5px; }
	.context-size { font-size: 0.6rem; color: var(--text-muted); background: rgba(16,185,129,0.1); padding: 0.1rem 0.4rem; border-radius: 4px; margin-left: auto; }
	.context-text { font-size: 0.8rem; color: var(--text-dim); white-space: pre-wrap; line-height: 1.4; margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid rgba(16,185,129,0.15); }

	/* Warning fill for token bar */
	.warning-fill { background: linear-gradient(90deg, #f59e0b, #f97316); }

	/* Admin message styling */
	.msg-wrapper.admin { align-self: center; max-width: 90%; }
	.msg-row.admin { flex-direction: row; }
	.admin-msg { background: rgba(168,85,247,0.12) !important; border-color: rgba(168,85,247,0.3) !important; border-radius: var(--radius-lg) !important; }
	.admin-badge { font-size: 0.65rem; font-weight: 700; color: #a855f7; text-transform: uppercase; letter-spacing: 0.5px; background: rgba(168,85,247,0.15); border: 1px solid rgba(168,85,247,0.3); border-radius: var(--radius-sm); padding: 0.1rem 0.5rem; display: inline-block; margin-bottom: 0.3rem; }

	/* Bot status & thinking details */
	.bot-meta {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		font-size: 0.72rem;
		margin-bottom: 0.5rem;
		align-items: center;
	}
	.msg-time {
		font-size: 0.68rem;
		color: var(--text-muted);
		opacity: 0.7;
		font-variant-numeric: tabular-nums;
		letter-spacing: 0.2px;
		user-select: none;
	}
	/* the time under an admin message sits on a pale purple bubble: not white */
	.admin-msg .msg-time.user-time, .admin-msg .msg-time { color: var(--text-dim); opacity: 1; }
	.msg-time.user-time {
		display: block;
		text-align: right;
		padding: 0.1rem 0.25rem 0 0;
		font-size: 0.67rem;
		color: rgba(255, 255, 255, 0.65);
		opacity: 1;
	}
	.model-badge {
		background: rgba(255, 255, 255, 0.05);
		padding: 0.15rem 0.45rem;
		border-radius: 6px;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: var(--text-muted);
		font-weight: 500;
	}
	.status-badge {
		padding: 0.15rem 0.45rem;
		border-radius: 6px;
		font-weight: 600;
		font-size: 0.7rem;
		text-transform: uppercase;
		letter-spacing: 0.3px;
	}
	.status-badge.queued {
		background: rgba(245, 158, 11, 0.12);
		color: #f59e0b;
		border: 1px solid rgba(245, 158, 11, 0.25);
	}
	.status-badge.tool {
		background: rgba(59, 130, 246, 0.12);
		color: #3b82f6;
		border: 1px solid rgba(59, 130, 246, 0.25);
	}
	.status-badge.tool.finished {
		background: rgba(16, 185, 129, 0.08);
		color: #10b981;
		border: 1px solid rgba(16, 185, 129, 0.2);
	}
	.status-badge.thinking {
		background: rgba(168, 85, 247, 0.12);
		color: #a855f7;
		border: 1px solid rgba(168, 85, 247, 0.25);
	}
	.think-details {
		width: 100%;
		margin: 0.6rem 0;
		border-left: 3px solid rgba(168, 85, 247, 0.45);
		background: rgba(0, 0, 0, 0.15);
		border-radius: 0 var(--radius-md) var(--radius-md) 0;
	}
	.think-details summary {
		list-style: none;
		cursor: pointer;
		outline: none;
		user-select: none;
	}
	.think-details summary::-webkit-details-marker {
		display: none;
	}
	.think-summary {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.4rem 0.7rem;
		font-size: 0.75rem;
		color: #a855f7;
		font-weight: 600;
	}
	.think-summary::before {
		content: '▶';
		font-size: 0.55rem;
		color: #a855f7;
		transition: transform 0.2s;
	}
	.think-details[open] .think-summary::before {
		transform: rotate(90deg);
	}
	.think-text {
		padding: 0.5rem 0.7rem;
		font-size: 0.8rem;
		font-family: var(--font-mono, monospace);
		white-space: pre-wrap;
		color: var(--text-dim);
		line-height: 1.45;
		border-top: 1px solid rgba(255, 255, 255, 0.05);
	}

	/* Markdown body styles */
	.markdown-body { line-height: 1.6; word-break: break-word; }
	.markdown-body :global(p) { margin: 0.4em 0; }
	.markdown-body :global(p:first-child) { margin-top: 0; }
	.markdown-body :global(p:last-child) { margin-bottom: 0; }
	.markdown-body :global(h1), .markdown-body :global(h2), .markdown-body :global(h3) { margin: 0.6em 0 0.3em; font-weight: 600; }
	.markdown-body :global(h1) { font-size: 1.3em; }
	.markdown-body :global(h2) { font-size: 1.15em; }
	.markdown-body :global(h3) { font-size: 1.05em; }
	.markdown-body :global(ul), .markdown-body :global(ol) { margin: 0.4em 0; padding-left: 1.5em; }
	.markdown-body :global(li) { margin: 0.15em 0; }
	.markdown-body :global(code) { background: rgba(0,0,0,0.3); padding: 0.15em 0.35em; border-radius: 4px; font-size: 0.88em; font-family: 'Consolas', 'Monaco', monospace; }
	.markdown-body :global(pre) { background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.08); border-radius: var(--radius-md); padding: 0.8em 1em; overflow-x: auto; margin: 0.5em 0; }
	.markdown-body :global(pre code) { background: none; padding: 0; font-size: 0.85em; }
	.markdown-body :global(blockquote) { border-left: 3px solid var(--accent); margin: 0.5em 0; padding: 0.3em 0.8em; opacity: 0.85; }
	.markdown-body :global(table) { border-collapse: collapse; width: 100%; margin: 0.5em 0; font-size: 0.88em; }
	.markdown-body :global(th), .markdown-body :global(td) { border: 1px solid var(--glass-border); padding: 0.35em 0.6em; text-align: left; }
	.markdown-body :global(th) { background: var(--surface-sunken); font-weight: 600; }
	.markdown-body :global(a) { color: var(--accent); text-decoration: underline; }
	.markdown-body :global(strong) { font-weight: 600; }
	.markdown-body :global(hr) { border: none; border-top: 1px solid var(--glass-border); margin: 0.6em 0; }
	.user-text { white-space: pre-wrap; }
	.msg-content { white-space: normal; }

	/* Admin notification banner */
	.admin-notif {
		position: absolute; top: 0; left: 0; right: 0; z-index: 100;
		display: flex; align-items: center; gap: 0.75rem;
		padding: 0.75rem 1.2rem;
		background: color-mix(in srgb, #a855f7 14%, var(--bg-secondary)); border-bottom: 2px solid rgba(168,85,247,0.4);
		cursor: pointer; transition: background 0.2s;
		animation: slideDown 0.35s cubic-bezier(0.16,1,0.3,1);
	}
	.admin-notif:hover { background: rgba(168,85,247,0.25); }
	.admin-notif-icon { font-size: 1.2rem; }
	.admin-notif-text { flex: 1; font-size: 0.85rem; color: #c4b5fd; }
	.admin-notif-text strong { color: #a855f7; }
	.admin-notif-btn { background: rgba(168,85,247,0.2); border: 1px solid rgba(168,85,247,0.4); color: #a855f7; padding: 0.3rem 0.7rem; border-radius: 6px; font-size: 0.75rem; font-weight: 700; cursor: pointer; transition: all 0.15s; }
	.admin-notif-btn:hover { background: rgba(168,85,247,0.4); }
	.admin-notif-close { background: none; border: none; color: rgba(255,255,255,0.4); font-size: 1rem; cursor: pointer; padding: 0.2rem; }
	.admin-notif-close:hover { color: white; }
	@keyframes slideDown { from { opacity:0; transform:translateY(-100%); } to { opacity:1; transform:translateY(0); } }

	/* Image in message bubbles */
	.msg-image { margin-top: 0.5rem; }
	.msg-image img { max-width: 300px; max-height: 250px; border-radius: var(--radius-md); border: 1px solid var(--glass-border); cursor: pointer; transition: transform 0.15s, box-shadow 0.15s; object-fit: cover; }
	.msg-image img:hover { transform: scale(1.03); box-shadow: 0 4px 20px rgba(0,0,0,0.4); }

	/* Pending image preview */
	.pending-image-preview { position: relative; display: inline-block; margin-bottom: 0.5rem; }
	.pending-image-preview img { max-width: 200px; max-height: 120px; border-radius: var(--radius-md); border: 2px solid var(--accent); object-fit: cover; }
	.preview-clear { position: absolute; top: -6px; right: -6px; width: 22px; height: 22px; border-radius: 50%; background: rgba(239,68,68,0.9); color: white; border: none; cursor: pointer; font-size: 0.7rem; display: flex; align-items: center; justify-content: center; }

	/* Input row with attach button */
	.input-row { display: flex; gap: 0.5rem; align-items: flex-end; width: 100%; }
	.chat-textarea {
		flex: 1; resize: none; overflow-y: auto;
		min-height: 40px; max-height: 144px; /* ~6 lines */
		padding: 0.6rem 0.8rem; font-size: 0.95rem; line-height: 1.5;
		border: 1px solid var(--glass-border); border-radius: var(--radius-md);
		background: var(--bg-secondary); color: var(--text-main);
		font-family: inherit; outline: none; transition: border-color 0.2s;
	}
	.chat-textarea:focus { border-color: var(--accent); }
	.chat-textarea:disabled { cursor: not-allowed; background: var(--surface-sunken); opacity: 0.7; }
	.chat-textarea::placeholder { color: var(--text-muted); }
	.btn-attach { background: var(--hover-tint); border: 1px solid var(--glass-border); color: var(--text-dim); width: 40px; height: 40px; border-radius: var(--radius-md); cursor: pointer; font-size: 1.1rem; display: flex; align-items: center; justify-content: center; transition: all 0.2s; flex-shrink: 0; }
	.btn-attach:hover { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
	.btn-call-admin { background: var(--hover-tint); border: 1px solid var(--glass-border); color: var(--text-dim); width: 40px; height: 40px; border-radius: var(--radius-md); cursor: pointer; font-size: 1.1rem; display: flex; align-items: center; justify-content: center; transition: all 0.2s; flex-shrink: 0; }
	.btn-call-admin:hover { background: rgba(251,146,60,0.15); border-color: #f97316; color: #f97316; }
	.call-admin-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.55); z-index: 1000; display: flex; align-items: center; justify-content: center; }
	.call-admin-modal { background: var(--bg-secondary); border: 1px solid var(--glass-border); border-radius: var(--radius-lg); padding: 1.5rem; width: min(480px, 90vw); display: flex; flex-direction: column; gap: 0.5rem; }
	.call-admin-modal h3 { margin: 0 0 0.25rem; font-size: 1.05rem; color: var(--text-main); }


	/* Admin takeover banner */
	.admin-takeover-banner {
		display: flex; align-items: center; gap: 0.75rem;
		padding: 0.75rem 1.5rem; margin: 0;
		background: rgba(168, 85, 247, 0.1);
		border-top: 2px solid rgba(168, 85, 247, 0.5);
		border-bottom: 2px solid rgba(168, 85, 247, 0.5);
		animation: takeover-pulse 2s ease-in-out infinite;
	}
	.takeover-icon { font-size: 1.3rem; }
	.takeover-text { font-size: 0.85rem; color: #c4b5fd; font-weight: 500; }
	:global([data-theme="light"]) .takeover-text { color: #6b21a8; font-weight: 600; }
	@keyframes takeover-pulse {
		0%, 100% { background: rgba(168, 85, 247, 0.08); }
		50% { background: rgba(168, 85, 247, 0.15); }
	}

	/* IA blocked banner */
	.ia-blocked-banner {
		display: flex; align-items: center; gap: 0.75rem;
		padding: 0.75rem 1.5rem;
		background: rgba(239, 68, 68, 0.1);
		border-top: 2px solid rgba(239, 68, 68, 0.5);
		border-bottom: 2px solid rgba(239, 68, 68, 0.5);
	}
	.blocked-text { font-size: 0.85rem; color: #fca5a5; font-weight: 500; }
	:global([data-theme="light"]) .blocked-text { color: #b91c1c; font-weight: 600; }
	/* Pending message preview in modal */
	.pending-msg-preview {
		display: flex; flex-direction: column; gap: 0.2rem;
		padding: 0.6rem 0.8rem; margin-bottom: 0.75rem;
		background: rgba(59,130,246,0.08); border: 1px solid rgba(59,130,246,0.2);
		border-radius: var(--radius-md);
	}
	.pending-label { font-size: 0.7rem; font-weight: 700; color: var(--accent); }
	.pending-text { font-size: 0.8rem; color: var(--text-main); font-style: italic; }
	/* Auto-compress notification */
	.auto-compress-notif {
		display: flex; align-items: center; gap: 0.5rem;
		padding: 0.6rem 1rem; margin-bottom: 0.5rem;
		background: rgba(16,185,129,0.1); border: 1px solid rgba(16,185,129,0.25);
		border-radius: var(--radius-lg); font-size: 0.8rem; color: #10b981; font-weight: 600;
		animation: compressIn 0.4s ease-out;
	}
	@keyframes compressIn { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: translateY(0); } }

	/* Queue banner (G-52) — no backdrop-filter per G-49 */
	.queue-banner {
		padding: 0.6rem 1.5rem; margin: 0;
		background: rgba(245, 158, 11, 0.1);
		border-top: 2px solid rgba(245, 158, 11, 0.4);
		border-bottom: 2px solid rgba(245, 158, 11, 0.4);
		animation: slideDown 0.35s cubic-bezier(0.16,1,0.3,1);
	}
	.queue-banner-content {
		display: flex; align-items: center; gap: 0.75rem;
	}
	.queue-icon { font-size: 1.2rem; }
	.queue-info { flex: 1; display: flex; flex-direction: column; gap: 0.15rem; }
	.queue-label { font-size: 0.85rem; color: #fbbf24; font-weight: 500; }
	.queue-label strong { color: #f59e0b; font-weight: 800; }
	.queue-wait { font-size: 0.72rem; color: var(--text-muted); }
	.queue-cancel-btn {
		background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.3);
		color: #f87171; border-radius: 6px; padding: 0.3rem 0.7rem;
		font-size: 0.72rem; font-weight: 700; cursor: pointer; transition: all 0.2s;
		white-space: nowrap;
	}
	.queue-cancel-btn:hover { background: rgba(239, 68, 68, 0.25); border-color: #ef4444; }
	.queue-progress-bg {
		height: 3px; background: rgba(245, 158, 11, 0.15); border-radius: 2px;
		margin-top: 0.4rem; overflow: hidden;
	}
	.queue-progress-fill {
		height: 100%; width: 40%;
		background: linear-gradient(90deg, #f59e0b, #fbbf24);
		animation: queueSlide 1.5s ease-in-out infinite;
		border-radius: 2px;
	}
	@keyframes queueSlide {
		0% { transform: translateX(-100%); }
		100% { transform: translateX(350%); }
	}

	.status-badge.timer-badge {
		background: rgba(139, 92, 246, 0.15);
		color: #c084fc;
		border: 1px solid rgba(139, 92, 246, 0.35);
		font-family: var(--font-mono, monospace);
		font-size: 0.68rem;
		text-transform: none;
		letter-spacing: 0;
	}

	.bot .msg-content.thinking-active {
		background: linear-gradient(90deg, rgba(139, 92, 246, 0.08) var(--progress-percent), var(--glass-bg) var(--progress-percent)) !important;
		border-color: rgba(139, 92, 246, 0.25) !important;
	}

	@keyframes pulseProgress {
		0%, 100% { border-color: rgba(139, 92, 246, 0.25); box-shadow: 0 4px 15px rgba(0,0,0,0.1); }
		50% { border-color: rgba(139, 92, 246, 0.65); box-shadow: 0 4px 15px rgba(0,0,0,0.1), inset 0 0 0 9999px rgba(139, 92, 246, 0.16); }
	}
	.pulse-progress {
		animation: pulseProgress 2s infinite ease-in-out !important;
	}

	/* Unread message separator & scroll to bottom */
	.unread-separator {
		display: flex;
		align-items: center;
		margin: 1.5rem 0;
		color: var(--text-muted, #94a3b8);
		font-size: 0.8rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}
	.unread-separator-line {
		flex: 1;
		height: 1px;
		background: linear-gradient(90deg, transparent, rgba(239, 68, 68, 0.4), transparent);
	}
	.unread-separator-text {
		padding: 0 0.8rem;
		color: #f87171;
	}
	.scroll-to-bottom-btn {
		position: absolute;
		bottom: 90px;
		right: 20px;
		background: var(--surface-raised);
		border: 1px solid var(--border-strong);
		color: var(--text-main);
		padding: 0.5rem 1rem;
		border-radius: var(--radius-md);
		font-size: 0.85rem;
		cursor: pointer;
		display: flex;
		align-items: center;
		gap: 0.4rem;
		z-index: 10;
		box-shadow: var(--popover-shadow);
		transition: background 0.15s ease, border-color 0.15s ease;
	}
	.scroll-to-bottom-btn:hover {
		background: var(--hover-tint);
		border-color: var(--accent);
	}

	/* Mobile AI top bar & Drawer */
	.ai-mobile-top-bar { display: none; }
	.mobile-drawer-overlay {
		position: fixed; inset: 0; background: rgba(0,0,0,0.65);
		z-index: 1000; display: flex; justify-content: flex-start;
	}
	.mobile-history-drawer {
		width: 82%; max-width: 320px; height: 100%;
		background: var(--surface-raised); border-right: 1px solid var(--glass-border);
		padding: 1rem; display: flex; flex-direction: column; gap: 0.5rem;
		box-shadow: 4px 0 24px rgba(0,0,0,0.5);
	}
	.drawer-header { display: flex; justify-content: space-between; align-items: center; padding-bottom: 0.5rem; border-bottom: 1px solid var(--glass-border); }
	.drawer-header h3 { font-size: 0.95rem; margin: 0; color: var(--text-main); }
	.drawer-conv-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 0.4rem; }

	@media (max-width: 900px) {
		.ai-header { display: none; }
		/* the conversation fills the screen edge to edge, between the top bar and the tab bar */
		.ai-wrap { height: auto; }
		.ai-page { flex: 0 0 auto; flex-direction: column; margin: -0.5rem -0.5rem calc(-1 * var(--pane-bleed, 0px)); height: calc(var(--pane-h, calc(100vh - 96px)) + var(--pane-bleed, 0px)); gap: 0.35rem; }
		.chat-sidebar { display: none !important; }
		.chat-main {
			width: 100% !important;
			flex: 1;
			min-height: 0;
			padding: 0.35rem !important;
			border-radius: 0 !important;
			border: none !important;
			box-shadow: none !important;
		}
		.ai-mobile-top-bar {
			display: flex;
			gap: 0.35rem;
			padding: 0.25rem 0.4rem;
			height: 34px;
			box-sizing: border-box;
			border-radius: 6px;
			margin-bottom: 0.35rem;
			align-items: center;
			background: rgba(255, 255, 255, 0.03);
			border: 1px solid rgba(255, 255, 255, 0.08);
			flex-shrink: 0;
		}
		.ai-top-btn {
			background: rgba(255, 255, 255, 0.04);
			border: 1px solid rgba(255, 255, 255, 0.08);
			color: var(--text-dim);
			font-size: 0.7rem;
			font-weight: 600;
			height: 26px;
			padding: 0 0.5rem;
			border-radius: 4px;
			cursor: pointer;
			display: flex;
			align-items: center;
			gap: 0.25rem;
			white-space: nowrap;
		}
		.ai-top-btn.call-admin { color: #f87171; border-color: rgba(239, 68, 68, 0.35); background: rgba(239, 68, 68, 0.08); margin-left: auto; }
		
		/* Header compaction on mobile */
		.chat-main header {
			padding: 0.25rem 0.4rem !important;
			min-height: auto;
			flex-wrap: nowrap;
			align-items: center;
			gap: 0.4rem;
			border-bottom: 1px solid rgba(255, 255, 255, 0.06);
		}
		.chat-main header h2 {
			font-size: 0.85rem !important;
			font-weight: 700;
			max-width: 170px;
			white-space: nowrap;
			overflow: hidden;
			text-overflow: ellipsis;
			margin: 0;
		}
		.chat-main header .usage-bar { display: none !important; }
		.chat-main header .rag-status { display: none !important; }
		.chat-main header .compression-badge { font-size: 0.65rem; padding: 0.15rem 0.35rem; }
		.chat-main header .btn-sentinel { font-size: 0.68rem !important; padding: 0.2rem 0.45rem !important; }

		/* Ultra-compact messages layout on mobile */
		.messages-container {
			padding: 0.35rem 0.2rem !important;
			gap: 0.4rem !important;
		}
		.msg-wrapper {
			max-width: 98% !important;
			width: 100%;
		}
		.msg-row {
			gap: 0 !important;
		}
		.msg-row .avatar {
			display: none !important;
		}
		.msg-content {
			padding: 0.45rem 0.6rem !important;
			font-size: 0.8rem !important;
			line-height: 1.35 !important;
			border-radius: 6px !important;
			width: 100%;
			box-sizing: border-box;
		}
		.bot-meta {
			font-size: 0.65rem !important;
			gap: 0.3rem !important;
			margin-bottom: 0.25rem !important;
		}
		.bot-meta .model-badge, .bot-meta .timer-badge {
			font-size: 0.62rem !important;
			padding: 0.1rem 0.3rem !important;
		}

		/* Compact input area on mobile */
		.input-area {
			padding: 0.3rem !important;
			border-radius: 6px !important;
			margin-top: 0.25rem !important;
		}
		.input-row {
			gap: 0.3rem !important;
		}
		.chat-textarea {
			min-height: 34px !important;
			max-height: 72px !important;
			padding: 0.35rem 0.5rem !important;
			font-size: 0.82rem !important;
			border-radius: 4px !important;
		}
		.btn-attach {
			width: 34px !important;
			height: 34px !important;
			border-radius: 4px !important;
			display: flex;
			align-items: center;
			justify-content: center;
		}
		.btn-primary, .btn-stop {
			padding: 0.35rem 0.7rem !important;
			font-size: 0.78rem !important;
			height: 34px !important;
			border-radius: 4px !important;
		}
	}

	.starters { margin: auto 0 0; padding: 1rem 0.25rem 0.5rem; display: flex; flex-direction: column; gap: 0.6rem; }
	.starters-title { margin: 0; font-size: 0.85rem; font-weight: 700; color: var(--text-dim); }
	.starters-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.5rem; }
	.starter { display: flex; align-items: center; gap: 0.6rem; min-width: 0; padding: 0.7rem 0.85rem; border-radius: var(--radius-lg); border: 1px solid var(--glass-border); background: var(--hover-tint); color: var(--text-main); font: inherit; font-size: 0.88rem; text-align: left; cursor: pointer; transition: border-color 0.15s, background 0.15s; }
	.starter :global(svg) { flex-shrink: 0; color: var(--accent); }
	.starter span { min-width: 0; }
	.starter:hover:not(:disabled) { border-color: var(--accent); background: var(--accent-soft); }
	.starter:disabled { opacity: 0.5; cursor: not-allowed; }
	@media (max-width: 420px) { .starters-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
