import React, { useMemo, useEffect } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { useStore } from "@/store/useStore";

export default function HumanAnatomy() {
  const { nodes, scene } = useGLTF("/human_anatomy.glb") as any;
  const report = useStore((s) => s.report);

  // 1. High-Saturation Medical Material Palette
  const materials = useMemo(() => {
    return {
      shell: new THREE.MeshPhysicalMaterial({
        color: "#d1fdff",
        transparent: true,
        opacity: 0.1, 
        transmission: 1.0,
        roughness: 0,
        metalness: 0.1,
      }),
      brain: new THREE.MeshStandardMaterial({ color: "#ff4081", emissive: "#ff4081", emissiveIntensity: 0.5 }),
      heart: new THREE.MeshStandardMaterial({ color: "#ff1744", emissive: "#ff1744", emissiveIntensity: 0.8 }),
      lungs: new THREE.MeshStandardMaterial({ color: "#00e5ff", emissive: "#00e5ff", emissiveIntensity: 0.5 }),
      liver: new THREE.MeshStandardMaterial({ color: "#64dd17", emissive: "#64dd17", emissiveIntensity: 0.5 }),
      kidneys: new THREE.MeshStandardMaterial({ color: "#ffea00", emissive: "#ffea00", emissiveIntensity: 0.5 }),
      stomach: new THREE.MeshStandardMaterial({ color: "#ff9100", emissive: "#ff9100", emissiveIntensity: 0.3 }),
      default: new THREE.MeshStandardMaterial({ color: "#ffffff", transparent: true, opacity: 0.25 }),
    };
  }, []);

  useEffect(() => {
    if (!scene) return;

    // Use scene.traverse to ensure we hit every nested mesh
    scene.traverse((node: any) => {
      if (node.isMesh) {
        const n = node.name.toLowerCase();
        
        // 2. Comprehensive medical name matching
        if (n.includes("body") || n.includes("skin") || n.includes("man") || n.includes("human") || n.includes("male") || n.includes("shell")) {
          node.material = materials.shell;
        } else if (n.includes("brain") || n.includes("cerebr") || n.includes("head") || n.includes("skull")) {
          node.material = materials.brain;
        } else if (n.includes("heart") || n.includes("cardiac") || n.includes("aorta")) {
          node.material = materials.heart;
        } else if (n.includes("lung") || n.includes("respirat") || n.includes("bronch")) {
          node.material = materials.lungs;
        } else if (n.includes("liver") || n.includes("hepat")) {
          node.material = materials.liver;
        } else if (n.includes("kidney") || n.includes("renal") || n.includes("nephr")) {
          node.material = materials.kidneys;
        } else if (n.includes("stomach") || n.includes("intestine") || n.includes("gut") || n.includes("colon") || n.includes("digest") || n.includes("abdominal")) {
          node.material = materials.stomach;
        } else {
          // If we can't find a name, it's either an bone or generic internal part
          node.material = materials.default;
        }
      }
    });
  }, [nodes, materials]);

  useFrame(() => {
    const getRisk = (name: string) => report?.organ_insights[name]?.numerical_score || 0;

    const applyRiskStyle = (mat: THREE.MeshStandardMaterial, risk: number) => {
      if (risk > 50) {
        mat.emissiveIntensity = 5.0; // Violent glow for critical areas
      } else if (risk > 25) {
        mat.emissiveIntensity = 1.5;
      } else {
        mat.emissiveIntensity = 0.5;
      }
    };

    applyRiskStyle(materials.brain, getRisk("brain"));
    applyRiskStyle(materials.heart, getRisk("heart"));
    applyRiskStyle(materials.lungs, getRisk("lungs"));
    applyRiskStyle(materials.liver, getRisk("liver"));
    applyRiskStyle(materials.kidneys, getRisk("kidneys"));
  });

  return (
    <group dispose={null} scale={1.3}>
      {/* Ensure the render order is correct so internal organs show behind clear shell if needed, but Three.js usually handles this with transparency */}
      <primitive object={nodes.Scene || nodes.RootNode || nodes.root || Object.values(nodes)[0]} />
    </group>
  );
}

useGLTF.preload("/human_anatomy.glb");
