// frontend/src/pages/blockchainVerification.tsx

'use client';

import React from 'react';
import { ExplanationText } from '../components/blockchain/ExplanationText'; // Ensure this path is correct

const BlockchainVerificationPage: React.FC = () => {
  return (
    <div className="max-w-7xl mx-auto px-6 py-10">
      <h1 className="text-3xl font-bold text-center mb-6 text-gray-800">
        Blockchain Verification
      </h1>
      <ExplanationText />
    </div>
  );
};

export default BlockchainVerificationPage; // Ensure this is the default export
