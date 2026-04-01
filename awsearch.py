import argparse
import sys
import os
import concurrent.futures
from core.wordlists import MaskEngine
from core.aws import AWSContext
from modules import get_enumerator

def parse_var_arg(arg: str) -> tuple[str, list[str]]:
    """
    Trata dinamicamente a injeção do analista em linha de comando.
    Formatos suportados [string, list, file_path]
    """
    if "=" not in arg:
        print(f"[!] Argumento inválido em --var: '{arg}'. Use chave=valor.")
        sys.exit(1)
        
    key, val = arg.split("=", 1)
    
    if os.path.isfile(val):
        with open(val, "r", encoding="utf-8") as f:
            words = [line.strip() for line in f if line.strip()]
        return key, words
    
    if "," in val:
        words = [w.strip() for w in val.split(",") if w.strip()]
        return key, words
    
    return key, [val]

def read_lines(filepath: str) -> list[str]:
    """Lê linhas de um arquivo e retorna uma lista de strings."""
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def handle_modular_help():
    """Intercepta o help tradicional caso o usuário peça ajuda para um módulo específico."""
    if "-h" not in sys.argv and "--help" not in sys.argv:
        return
        
    if "--service" not in sys.argv and "-s" not in sys.argv:
        return

    try:
        idx = sys.argv.index("--service") if "--service" in sys.argv else sys.argv.index("-s")
        svc_target = sys.argv[idx + 1].lower()
        
        if svc_target == "s3":
            print("AwSearch - S3 Module")
            print("  --deep-scan        Ativa validação de N endpoints Cloud S3 (Hosted-style global e regionais) bypassando limitações nativas DNS de contas modernas.")
            sys.exit(0)
            
        elif svc_target == "lambda":
            print("\nAwSearch - Lambda Module ")
            print("  --lam-mode         [stealth|active] Estratégia de Invocação Módulo Lambda (Default: stealth)")
            print("                       * stealth: Tenta apenas chamar Invoke(DryRun) no alvo. Gera 0 ruído Management.")
            print("                       * active : Tenta GetFunction na API pura. Alerta a conta, mas pode dumpar metadados e env vars.")
            sys.exit(0)
    except (ValueError, IndexError):
        pass 

def setup_arg_parser():
    """Configura e retorna o analisador de argumentos CLI."""
    parser = argparse.ArgumentParser(
        description="AwSearch - Cloud Asset BruteForce via Mask-Engine",
        usage="awsearch.py [options] [service] [service_options]",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    # Flags de Máscaras
    parser.add_argument("--masks", "-m", help="Máscara de geração de permutações ou string fixa unica (ex: '{target}-{service}-{env}')")
    parser.add_argument("--var", "-v", action="append", default=[], help="Valor padrão que alimentará a máscara. (ex: --var target=path/to/file --var env=dev,hml)")
    
    # Flags Lazy Mode
    parser.add_argument("--target", help="Valor de permutação genérico. O sistema usará nomes comuns de serviços e máscaras prefixadas.")
    parser.add_argument("--service", "-s", nargs="+", help="Modulo de enumeração de serviço alvo:\n   * s3\n   * lambda", default=["s3"])

    # Flags AWS Auth e OPSEC
    parser.add_argument("--profile", help="Nome do perfil definido em ~/.aws/credentials (ex: profileName)")
    parser.add_argument("--access-key", help="AWS Access Key ID")
    parser.add_argument("--secret-key", help="AWS Secret Access Key")
    parser.add_argument("--session-token", help="AWS Session Token")
    parser.add_argument("--region", help="Região alvo da enumeração (default: us-east-1)", default="us-east-1")
    parser.add_argument("--threads", "-t", type=int, default=3, help="Número de threads de varredura simultânea (Default: 3)")
    parser.add_argument("--delay-min", type=int, default=0, help="Tempo mínimo de espera entre requisições (milissegundos) (ex: 500)")
    parser.add_argument("--delay-max", type=int, default=0, help="Tempo máximo de espera entre requisições (milisegundos) (ex: 1500)")
    parser.add_argument("--deep-scan", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--lam-mode", choices=["stealth", "active"], default="stealth", help=argparse.SUPPRESS)

    # Flags de Operação
    parser.add_argument("--preview", nargs="?", const="all", default=False, help="Gera uma wordlist com as permutações sem atacar nenhum serviço.\nPor padrão retorna o valor diretamente no shell, caso informado um arquivo,salva os valores nesse arquivo.(ex: --preview senhas.txt)")

    return parser.parse_args()

def initialize_engine(args):
    """Inicializa a MaskEngine com base nas variáveis e máscaras fornecidas."""
    variables = {}
    for var_str in args.var:
        k, values = parse_var_arg(var_str)
        variables[k] = values

    masks = []
    if args.masks:
        if os.path.isfile(args.masks):
            masks = read_lines(args.masks)
        else:
            masks = [m.strip() for m in args.masks.split(',')]  
    else:
        if not args.target:
            print("[!] Falha ao iniciar MaskEngine - Use '--masks' ou '--target' para gerar uma lista.")
            sys.exit(1)
            
        masks = ["{target}-{service}-{env}"]

        if "target" not in variables:
            variables["target"] = read_lines(args.target) if os.path.isfile(args.target) else [args.target]
        if "service" not in variables:
            variables["service"] = args.service
        if "env" not in variables:
            variables["env"] = ["dev", "prod", "hml", "stg", "api", "bkp", "test", "v1", "v2", "uat"]

    return MaskEngine(masks=masks, variables=variables)

def handle_preview(engine, args):
    """Executa o modo de visualização caso a flag --preview tenha sido fornecida."""
    if not args.preview:
        return
        
    print(f"[*] Preview de Engine (Visualização de Máscaras):")
    try:
        if args.preview == "all":
            for word in engine.generate():
                print(word)
        else:
            filepath = args.preview
            with open(filepath, "w", encoding="utf-8") as f:
                for word in engine.generate():
                    f.write(f"{word}\n")
            print(f"[*] Preview completo salvo com sucesso em: {filepath}")
    except ValueError as e:
        print(str(e))
        sys.exit(1)
    
    sys.exit(0)

def validate_auth_args(args):
    """Garante que o usuário forneceu algum método de autenticação AWS."""
    if not args.profile and not (args.access_key and args.secret_key):
        print("\n[!] Uma forma de autenticação é necessária.")
        print("Use a flag '--profile [seu-perfil]' ou o par '--access-key / --secret-key'")
        sys.exit(1)

def setup_aws_context(args):
    """Configura o middleware de comunicação com a AWS."""
    try:
        aws_ctx = AWSContext(
            profile_name=args.profile,
            akia=args.access_key,
            secret=args.secret_key,
            token=args.session_token,
            region=args.region,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            deep_scan=args.deep_scan,
            lam_mode=args.lam_mode
        )

        print("[*] SDK Configurado com sucesso")

        if args.delay_min or args.delay_max:
            print(f"[*] Jitter ativado ({args.delay_min} - {args.delay_max} ms)")
        return aws_ctx
    except Exception as e:
        print(str(e))
        sys.exit(1)

def load_active_modules(args, aws_ctx):
    """Carrega e valida as permissões de cada serviço solicitado."""
    active_enumerators = []
    
    for svc in args.service:
        try:
            enum_instance = get_enumerator(svc, aws_ctx)
            enum_instance.validate_permissions()
            print(f"[*] Módulo {svc.upper()} carregado com sucesso")
            active_enumerators.append((svc, enum_instance))
        except RuntimeError as e:
            print(f"[!] Ignorando o módulo {svc.upper()} - {str(e)}")
        except ValueError as e:
            print(str(e))
            sys.exit(1)
            
    if not active_enumerators:
        print("\n[!] Nenhum módulo foi carregado com sucesso.")
        sys.exit(1)
            
    sobreviventes = [s for s, _ in active_enumerators]
    print(f"[*] Módulos Ativos ({len(active_enumerators)}): {', '.join(sobreviventes)}")  
    return active_enumerators

def execute_scan(engine, active_enumerators, threads):
    """Gerencia a execução paralela das threads de enumeração."""
    def worker_enum(w: str):
        res = []
        for svc_name, enumerator in active_enumerators:
            res.append((svc_name, enumerator.enumerate(w)))
        return w, res

    print(f"[*] Iniciando disparo [{threads} Threads]")
    
    try:
        count = 0
        word_gen = engine.generate()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as executor:
            active_futures = set()
            
            while True:
                while len(active_futures) < (threads * 2):
                    try:
                        next_word = next(word_gen)
                        active_futures.add(executor.submit(worker_enum, next_word))
                    except StopIteration:
                        break
                        
                if not active_futures:
                    break
                    
                done, active_futures = concurrent.futures.wait(
                    active_futures, return_when=concurrent.futures.FIRST_COMPLETED
                )
                
                for future in done:
                    count += 1
                    try:
                        w, results = future.result()
                        for svc_name, result in results:
                            if "Inexistente" not in result['status']:
                                sys.stdout.write("\r" + " " * 50 + "\r")
                                print(f"[+] ({svc_name.upper()}) {result['target']}")
                    except Exception:
                        pass

        print(f"\n[*] Fim do Reconhecimento. Total de permutações testadas: {count}")

    except KeyboardInterrupt:
        print(f"\n\n[!] Execução interrompida (Ctrl-C).")
        sys.exit(0)

def main():
    """Ponto de entrada principal que orquestra o fluxo da ferramenta."""
    handle_modular_help()
    args = setup_arg_parser()

    engine = initialize_engine(args)
    handle_preview(engine, args)
    
    validate_auth_args(args)
    aws_ctx = setup_aws_context(args)
    
    active_enumerators = load_active_modules(args, aws_ctx)
    execute_scan(engine, active_enumerators, args.threads)

if __name__ == "__main__":
    main()
