Class {
	#name : 'DsErrorHandlerTest',
	#superclass : 'DsJournalingTest',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'tests' }
DsErrorHandlerTest >> testBackgroundErrorIsWrittenAndEndsItsProcess [

	| process event |
	journal phase: 'a test'.
	self useTestEnvironment: [
			self withHandler: [
					process := [ self error: 'alone' ] forkAt: Processor activePriority + 1.
					self assert: process isTerminated ] ].
	event := (self eventsNamed: 'background') first.
	self assert: (event at: 'text') equals: 'alone'.
	self assert: (event at: 'during') equals: 'a test'
]

{ #category : 'tests' }
DsErrorHandlerTest >> testUninstallPutsTheOldHandlerBack [

	| accessor before |
	accessor := (DsErrorHandler journal: journal) accessor.
	before := ErrorHandler perform: accessor.
	self withHandler: [ self deny: (ErrorHandler perform: accessor) identicalTo: before ].
	self assert: (ErrorHandler perform: accessor) identicalTo: before
]

{ #category : 'private' }
DsErrorHandlerTest >> useTestEnvironment: aBlock [
	"SUnit catches the errors of the processes that a test forks. The error handler gets them only when it does not."

	DefaultExecutionEnvironment beActiveDuring: aBlock
]

{ #category : 'private' }
DsErrorHandlerTest >> withHandler: aBlock [

	| handler |
	handler := DsErrorHandler journal: journal.
	handler install.
	aBlock ensure: [ handler uninstall ]
]
