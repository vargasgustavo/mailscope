"""Specific error categories (section 27). Messages are user-facing (pt-BR)."""


class MailScopeError(Exception):
    user_message = "Ocorreu um erro inesperado."

    def __init__(self, detail: str | None = None):
        super().__init__(detail or self.user_message)
        self.detail = detail or self.user_message


class SourceNotFoundError(MailScopeError):
    user_message = "O arquivo não foi encontrado."


class InvalidFileError(MailScopeError):
    user_message = "O arquivo é inválido ou está vazio."


class UnsupportedFormatError(MailScopeError):
    user_message = "Formato de arquivo não suportado."


class CorruptedFileError(MailScopeError):
    user_message = "O arquivo parece estar corrompido."


class ProtectedFileError(MailScopeError):
    user_message = "O arquivo está protegido ou criptografado e não pode ser lido."


class UnsupportedVariantError(MailScopeError):
    user_message = "Esta variante do formato não é suportada."


class DependencyMissingError(MailScopeError):
    user_message = "Uma biblioteca necessária para este formato não está instalada."


class EncodingError(MailScopeError):
    user_message = "Falha ao decodificar o conteúdo."


class AttachmentUnavailableError(MailScopeError):
    user_message = "O anexo não está disponível."


class SecurityLimitExceeded(MailScopeError):
    user_message = "Um limite de segurança foi excedido; o processamento foi interrompido."


class DestinationError(MailScopeError):
    user_message = "O destino escolhido é inválido, sem permissão ou sem espaço."


class IndexingError(MailScopeError):
    user_message = "Falha na indexação."


class ExportError(MailScopeError):
    user_message = "Falha na exportação."


class SearchSyntaxError(MailScopeError):
    user_message = "Sintaxe de pesquisa inválida."


class OperationCancelled(MailScopeError):
    user_message = "Operação cancelada pelo usuário."
