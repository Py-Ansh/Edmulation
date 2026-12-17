
"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

export default function Crystal({ size = 100 }) {
  const mountRef = useRef(null);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const scene = new THREE.Scene();

    const camera = new THREE.PerspectiveCamera(
      45,
      container.clientWidth / container.clientHeight,
      0.1,
      100
    );
    camera.position.z = 6;

    const renderer = new THREE.WebGLRenderer({
      alpha: true,
      antialias: true,
    });

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.setClearColor(0x000000, 0);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.35;

    container.appendChild(renderer.domElement);

    scene.add(new THREE.AmbientLight(0xffffff, 1.1));

    const blueLight = new THREE.PointLight(0x2563eb, 90, 12);
    blueLight.position.set(-3, 1, 3);
    scene.add(blueLight);

    const purpleLight = new THREE.PointLight(0xa855f7, 100, 12);
    purpleLight.position.set(3, 2, 2);
    scene.add(purpleLight);

    const warmLight = new THREE.PointLight(0xffb85c, 75, 12);
    warmLight.position.set(0, -3, 2);
    scene.add(warmLight);

    const whiteLight = new THREE.DirectionalLight(0xffffff, 3);
    whiteLight.position.set(2, 4, 5);
    scene.add(whiteLight);

    const crystalGroup = new THREE.Group();
    scene.add(crystalGroup);

    crystalGroup.scale.setScalar(size / 100);

    const geometry = new THREE.IcosahedronGeometry(1.65, 1);

    const material = new THREE.MeshPhysicalMaterial({
      color: 0xaaa4d9,
      metalness: 0.8,
      roughness: 0.12,
      clearcoat: 1,
      clearcoatRoughness: 0.08,
      iridescence: 1,
      iridescenceIOR: 1.8,
      iridescenceThicknessRange: [100, 700],
      flatShading: true,
      side: THREE.DoubleSide,
    });

    const crystal = new THREE.Mesh(geometry, material);
    crystalGroup.add(crystal);

    const edgesGeometry = new THREE.EdgesGeometry(geometry);

    const edges = new THREE.LineSegments(
      edgesGeometry,
      new THREE.LineBasicMaterial({
        color: 0xc8b8ff,
        transparent: true,
        opacity: 0.28,
      })
    );

    crystalGroup.add(edges);

    const innerGeometry = new THREE.IcosahedronGeometry(0.85, 0);

    const innerMaterial = new THREE.MeshPhysicalMaterial({
      color: 0x5939b7,
      emissive: 0x26104f,
      emissiveIntensity: 0.8,
      metalness: 0.8,
      roughness: 0.15,
      flatShading: true,
    });

    const innerCrystal = new THREE.Mesh(
      innerGeometry,
      innerMaterial
    );

    innerCrystal.scale.setScalar(0.8);
    crystalGroup.add(innerCrystal);

    const ringGroup = new THREE.Group();
    crystalGroup.add(ringGroup);

    const ringGeometry = new THREE.TorusGeometry(2.05, 0.008, 8, 160);

    const ringMaterial = new THREE.MeshBasicMaterial({
      color: 0xb68aff,
      transparent: true,
      opacity: 0.55,
    });

    const ring = new THREE.Mesh(ringGeometry, ringMaterial);
    ring.rotation.x = 1.1;
    ring.rotation.y = 0.3;
    ringGroup.add(ring);

    const ring2 = new THREE.Mesh(
      new THREE.TorusGeometry(2.25, 0.005, 8, 160),
      new THREE.MeshBasicMaterial({
        color: 0x5797ff,
        transparent: true,
        opacity: 0.35,
      })
    );

    ring2.rotation.set(1.6, 0.5, 0.7);
    ringGroup.add(ring2);

    let mouseX = 0;
    let mouseY = 0;
    let targetX = 0;
    let targetY = 0;

    const handleMouseMove = (event) => {
      mouseX = (event.clientX / window.innerWidth - 0.5) * 0.7;
      mouseY = (event.clientY / window.innerHeight - 0.5) * 0.7;
    };

    window.addEventListener("mousemove", handleMouseMove);

    const clock = new THREE.Clock();
    let animationId;

    const animate = () => {
      animationId = requestAnimationFrame(animate);

      const elapsed = clock.getElapsedTime();

      targetX += (mouseY - targetX) * 0.025;
      targetY += (mouseX - targetY) * 0.025;

      crystalGroup.rotation.x = targetX + Math.sin(elapsed * 0.3) * 0.08;
      crystalGroup.rotation.y = targetY + elapsed * 0.12;

      crystal.position.y = Math.sin(elapsed * 0.7) * 0.08;
      innerCrystal.rotation.y = -elapsed * 0.18;

      ringGroup.rotation.y = elapsed * 0.08;

      renderer.render(scene, camera);
    };

    animate();

    const handleResize = () => {
      if (!container) return;

      const width = container.clientWidth;
      const height = container.clientHeight;

      camera.aspect = width / height;
      camera.updateProjectionMatrix();

      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    };

    const resizeObserver = new ResizeObserver(handleResize);
    resizeObserver.observe(container);

    return () => {
      cancelAnimationFrame(animationId);
      window.removeEventListener("mousemove", handleMouseMove);
      resizeObserver.disconnect();

      geometry.dispose();
      material.dispose();
      edgesGeometry.dispose();
      innerGeometry.dispose();
      innerMaterial.dispose();
      ringGeometry.dispose();
      ringMaterial.dispose();

      ring2.geometry.dispose();
      ring2.material.dispose();

      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [size]);

  return <div ref={mountRef} className="crystal-canvas" />;
}
