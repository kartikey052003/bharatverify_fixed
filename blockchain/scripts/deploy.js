/**
 * Deploy DocumentRegistry to local Hardhat node (or Sepolia).
 *
 * Usage:
 *   npx hardhat run scripts/deploy.js --network localhost
 *   npx hardhat run scripts/deploy.js --network sepolia
 *
 * After deploy, copy the contract address to ../.env as CONTRACT_ADDRESS=0x...
 */

const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
  const [deployer] = await ethers.getSigners();

  console.log("═══════════════════════════════════════════");
  console.log("  Bharatverify_last — Smart Contract Deploy");
  console.log("═══════════════════════════════════════════");
  console.log(`Deployer : ${deployer.address}`);
  console.log(`Balance  : ${ethers.formatEther(await ethers.provider.getBalance(deployer.address))} ETH`);
  console.log("───────────────────────────────────────────");

  // Deploy
  const DocumentRegistry = await ethers.getContractFactory("DocumentRegistry");
  console.log("Deploying DocumentRegistry...");
  const contract = await DocumentRegistry.deploy();
  await contract.waitForDeployment();

  const address = await contract.getAddress();
  console.log(`Contract deployed at: ${address}`);

  // Write address to a JSON file so the backend can pick it up
  const deployInfo = {
    network:          (await ethers.provider.getNetwork()).name,
    chainId:          (await ethers.provider.getNetwork()).chainId.toString(),
    contractAddress:  address,
    deployerAddress:  deployer.address,
    deployedAt:       new Date().toISOString(),
  };

  const outPath = path.join(__dirname, "../deployed.json");
  fs.writeFileSync(outPath, JSON.stringify(deployInfo, null, 2));
  console.log(`Deploy info written to ${outPath}`);

  // Verify on Etherscan (only if on testnet)
  const network = (await ethers.provider.getNetwork()).name;
  if (network !== "unknown" && network !== "hardhat") {
    console.log("\nWaiting 6 block confirmations before Etherscan verification...");
    await contract.deploymentTransaction().wait(6);
    try {
      await run("verify:verify", { address, constructorArguments: [] });
      console.log("Etherscan verification successful");
    } catch (e) {
      console.log("Etherscan verification failed (non-critical):", e.message);
    }
  }

  console.log("═══════════════════════════════════════════");
  console.log("NEXT STEPS:");
  console.log(`1. Add to .env:  CONTRACT_ADDRESS=${address}`);
  console.log(`2. Add to .env:  DEPLOYER_PRIVATE_KEY=<hardhat account #0 key>`);
  console.log("═══════════════════════════════════════════");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
