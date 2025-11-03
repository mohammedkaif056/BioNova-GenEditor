import { useState, useEffect } from 'react';
import { useAccount } from 'wagmi';
import { Web3Provider } from '@ethersproject/providers'; // Ethers v6-style import
import { formatEther } from '@ethersproject/units';     // Ethers v6-style import

import { config } from '../blockchain/contracts';
import { useChainSightStore } from '../stores/chainSightStore';
import { clearWalletClientCache } from '../../contracts/contract-service';

type WalletAccount = {
  address: string | undefined;
  isConnected: boolean;
  isConnecting: boolean;
  isDisconnected: boolean;
  balance: string;
  isCorrectNetwork: boolean;
  networkName: string;
};

const LOCAL_CHAIN_ID = '0x7a69'; // 31337 in hex - default Hardhat local chain

export function useWalletAccount(): WalletAccount {
  const { address, isConnected, isConnecting, isDisconnected, status } = useAccount();
  const { wallet, setWalletState } = useChainSightStore();

  const [balance, setBalance] = useState<string>('0.0000');
  const [isCorrectNetwork, setIsCorrectNetwork] = useState<boolean>(false);
  const [networkName, setNetworkName] = useState<string>('Not Connected');

  useEffect(() => {
    async function checkNetworkAndBalance() {
      if (!window.ethereum || !address) {
        setBalance('0.0000');
        setIsCorrectNetwork(false);
        setNetworkName('MetaMask Not Available');
        return;
      }

      try {
        const provider = new Web3Provider(window.ethereum);
        const chainId = await window.ethereum.request({ method: 'eth_chainId' });

        if (chainId === LOCAL_CHAIN_ID) {
          setIsCorrectNetwork(true);
          setNetworkName('Local Hardhat Network');

          const balanceBigNumber = await provider.getBalance(address);
          const balanceEth = formatEther(balanceBigNumber);
          setBalance(parseFloat(balanceEth).toFixed(4));
        } else {
          setIsCorrectNetwork(false);
          setNetworkName(`Wrong Network (chainId: ${chainId})`);
          setBalance('0.0000');
        }
      } catch (err) {
        console.error('Error checking network or balance:', err);
        setBalance('0.0000');
        setIsCorrectNetwork(false);
        setNetworkName('Network Error');
      }
    }

    checkNetworkAndBalance();

    if (window.ethereum) {
      window.ethereum.on('chainChanged', () => window.location.reload());
      window.ethereum.on('accountsChanged', () => window.location.reload());
    }
  }, [address]);

  useEffect(() => {
    // Sync with global wallet state
    if (isConnected && address) {
      setWalletState({ address, isConnected: true });
    } else if (!isConnected && wallet.isConnected) {
      clearWalletClientCache();
      setWalletState({ address: undefined, isConnected: false });
    }
  }, [address, isConnected, wallet.isConnected, setWalletState]);

  return {
    address,
    isConnected,
    isConnecting,
    isDisconnected,
    balance,
    isCorrectNetwork,
    networkName,
  };
}
