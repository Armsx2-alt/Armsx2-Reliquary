// SPDX-FileCopyrightText: 2002-2026 PCSX2 Dev Team
// SPDX-License-Identifier: GPL-3.0+

#pragma once
#include <chrono>
#include <deque>
#include <atomic>
#include <chrono>
#include <mutex>
#include <tuple>
#include <vector>
#ifdef _WIN32
#include <winsock2.h>
#elif defined(__POSIX__)
#define INVALID_SOCKET -1
#endif

#include "DEV9/SimpleQueue.h"
#include "DEV9/Sessions/BaseSession.h"
#include "DEV9/PacketReader/IP/TCP/TCP_Packet.h"

#include <algorithm>
#include <cstdio>
#include "common/Console.h"

namespace Sessions
{
	inline void Header53001(const char* dir, int ps2Port, int state, PacketReader::IP::TCP::TCP_Packet& tcp)
	{
		u8 raw[64] = {};
		int length = 0;
		for (const auto* option : tcp.options)
			if (length + option->GetLength() <= static_cast<int>(sizeof(raw)))
				option->WriteBytes(raw, &length);
		char hex[sizeof(raw) * 3 + 1] = {};
		for (int i = 0; i < length; i++)
			std::snprintf(hex + i * 3, 4, "%02X ", raw[i]);
		Console.WriteLn("[P53001] ps2port=%d HDR %s state=%d flags=%s%s%s%s seq=%u ack=%u win=%u opts=%s", ps2Port, dir, state,
			tcp.GetSYN() ? "S" : "", tcp.GetACK() ? "A" : "", tcp.GetRST() ? "R" : "", tcp.GetFIN() ? "F" : "",
			tcp.sequenceNumber, tcp.acknowledgementNumber, static_cast<unsigned>(tcp.windowSize), hex);
	}

	inline void Dump53001(const char* dir, int ps2Port, const u8* data, int len)
	{
		Console.WriteLn("[P53001] ps2port=%d %s len=%d", ps2Port, dir, len);
		for (int i = 0; i < std::min(len, 512); i += 16)
		{
			char line[16 * 3 + 1] = {};
			for (int j = 0; j < 16 && i + j < len; j++)
				std::snprintf(line + j * 3, 4, "%02X ", data[i + j]);
			Console.WriteLn("[P53001] ps2port=%d   %04X: %s", ps2Port, i, line);
		}
	}

	class TCP_Session : public BaseSession
	{
	private:
		enum struct TCP_State
		{
			None,
			SendingSYN_ACK,
			SentSYN_ACK,
			Connected,
			Closing_ClosedByPS2,
			Closing_ClosedByPS2ThenRemote_WaitingForAck,
			Closing_ClosedByRemote,
			Closing_ClosedByRemoteThenPS2_WaitingForAck,
			CloseCompletedFlushBuffer, // Send any remaining packets in recvBuff
			CloseCompleted,
		};
		enum struct NumCheckResult
		{
			OK,
			OldSeq,
			Bad
		};

		SimpleQueue<ReceivedPayload> _recvBuff;

#ifdef _WIN32
		SOCKET client = INVALID_SOCKET;
#elif defined(__POSIX__)
		int client = INVALID_SOCKET;
#endif

		TCP_State state = TCP_State::None;

		u16 srcPort = 0;
		u16 destPort = 0;

		u16 maxSegmentSize = 1460; // Accesed by both in and out threads, but set only on connect thread
		int windowScale = 0;
		std::atomic<int> windowSize{1460};

		// Retransmission, all guarded by myNumberSentry
		std::deque<u8> resendData;
		u32 resendSeq = 0; // sequence number of resendData.front()
		int dupAcks = 0;
		std::chrono::steady_clock::time_point resendTimer;

		u32 lastRecivedTimeStamp; // Accesed by both in and out threads
		std::chrono::steady_clock::time_point timeStampStart; // Set by in thread on connect, read by in and out threads
		bool sendTimeStamps = false; // Accesed by out thread only

		const int receivedPS2SeqNumberCount = 5;
		u32 expectedSeqNumber; // Accesed by out thread only
		std::vector<u32> receivedPS2SeqNumbers; // Accesed by out thread only

		std::mutex myNumberSentry;
		const int oldMyNumCount = 64;
		u32 _MySequenceNumber = 1;
		std::vector<u32> _OldMyNumbers;
		u32 _ReceivedAckNumber = 1;
		std::atomic<bool> myNumberACKed{true};

	public:
		TCP_Session(ConnectionKey parKey, PacketReader::IP::IP_Address parAdapterIP);

		virtual std::optional<ReceivedPayload> Recv();
		virtual bool Send(PacketReader::IP::IP_Payload* payload);
		virtual void Reset();

		virtual ~TCP_Session();

	private:
		// Async functions
		void PushRecvBuff(ReceivedPayload tcp);
		std::optional<ReceivedPayload> PopRecvBuff();

		void IncrementMyNumber(u32 amount);
		void UpdateReceivedAckNumber(u32 ack);
		u32 GetMyNumber();
		u32 GetOutstandingSequenceLength();
		bool ShouldWaitForAck();
		std::tuple<u32, std::vector<u32>> GetAllMyNumbers();
		void ResetMyNumbers();

		NumCheckResult CheckRepeatSYNNumbers(PacketReader::IP::TCP::TCP_Packet* tcp);
		NumCheckResult CheckNumbers(PacketReader::IP::TCP::TCP_Packet* tcp, bool rejectOldSeq = false);
		// Returns a - b, accounting for overflow
		s32 GetDelta(u32 a, u32 b);
		// Returns true if errored
		bool ValidateEmptyPacket(PacketReader::IP::TCP::TCP_Packet* tcp, bool ignoreOld = true);

		// PS2 sent SYN
		std::optional<ReceivedPayload> ConnectTCPComplete(bool success);
		bool SendConnect(PacketReader::IP::TCP::TCP_Packet* tcp);
		bool SendConnected(PacketReader::IP::TCP::TCP_Packet* tcp);

		bool SendData(PacketReader::IP::TCP::TCP_Packet* tcp);
		bool SendNoData(PacketReader::IP::TCP::TCP_Packet* tcp);

		/*
		 * On close by PS2
		 * S1: PS2 Sends FIN+ACK
		 * S2: CloseByPS2Stage1_2 sends ACK, state set to Closing_ClosedByPS2
		 * S3: When server closes socket, we send FIN in CloseByPS2Stage3
		 * and set state to Closing_ClosedByPS2ThenRemote_WaitingForAck
		 * S4: PS2 then Sends ACK
		 */
		bool CloseByPS2Stage1_2(PacketReader::IP::TCP::TCP_Packet* tcp);
		ReceivedPayload CloseByPS2Stage3();
		bool CloseByPS2Stage4(PacketReader::IP::TCP::TCP_Packet* tcp);

		/*
		 * On close By Server
		 * S1: CloseByRemoteStage1 sends FIN+ACK, state set to Closing_ClosedByRemote
		 * S2: PS2 Will then sends ACK, this is only checked after stage4
		 * S3: PS2 Will send FIN, possible in the previous ACK packet
		 * S4: CloseByRemoteStage3_4 sends ACK, state set to
		 * Closing_ClosedByRemoteThenPS2_WaitingForAck
		 * we then check if S3 has been completed
		 */
		ReceivedPayload CloseByRemoteStage1();
		bool CloseByRemoteStage2_ButAfter4(PacketReader::IP::TCP::TCP_Packet* tcp);
		bool CloseByRemoteStage3_4(PacketReader::IP::TCP::TCP_Packet* tcp);

		// Error on sending data
		void CloseByRemoteRST();

		// Returned TCP_Packet takes ownership of data
		std::unique_ptr<PacketReader::IP::TCP::TCP_Packet> CreateBasePacket(PacketReader::PayloadData* data = nullptr);

		void CloseSocket();
	};
} // namespace Sessions
