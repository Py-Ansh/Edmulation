import Link from "next/link";
import { FiGithub, FiArrowUpRight } from "react-icons/fi";

export default function Footer() {
    return (
        <footer className="footer">
            <div className="footer-inner">

                <div className="footer-top">
                    <div className="footer-brand">
                        <Link href="/" className="footer-logo">
                            EDMULATION<span>.</span>
                        </Link>

                        <p>
                            Understand the world through
                            interactive learning and experimentation.
                        </p>
                    </div>

                    <div className="footer-links">
                        <div>
                            <h4>EXPLORE</h4>
                            <Link href="/simulations">Simulations</Link>
                            <Link href="/aitutor">AI Tutor</Link>
                        </div>

                        <div>
                            <h4>PLATFORM</h4>
                            <Link href="/about">About</Link>
                            <Link href="/contact">Contact</Link>
                        </div>

                        <div>
                            <h4>RESOURCES</h4>
                            <Link href="/privacy">Privacy Policy</Link>
                            <Link href="/terms">Terms of Service</Link>
                        </div>
                    </div>
                </div>

                <div className="footer-bottom">
                    <span>
                        © All rights reserved.
                    </span>

                    <a href="#top" className="footer-top-link">
                        <FiArrowUpRight />
                    </a>
                </div>

            </div>
        </footer>
    );
}
